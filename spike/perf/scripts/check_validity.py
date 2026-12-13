"""Schema validity check of generated datasets for the GraphMgr perf spike (FEAT feat-3-spike-base, ACC-010).

For each dataset directory, with the reference validator ``jsonschema``:

- checks the schemas (README section 6.1): both copies differ only in ``$schema``, each is a valid schema of its
  draft, uses only the allowed keywords and only the portable regex subset;
- checks every fixture case of ``fixtures/invalid-lines.jsonl`` (6.2) against both copies: the verdict must equal
  ``expected``;
- validates data lines against their schema (``node/<type>.json`` for ``nodes/``, ``edge/<type>.json`` for
  ``edges/``) in both copies: every line (default; s10k and s100k), or with ``--sample N`` a seeded sample of N lines
  over all shards (s1m and s12m: ``--sample 100000``, Phase 140). The sample is seeded by the dataset name
  (``random.Random("20261213/<dataset>")``), so it is the same on every host.

Run with the pinned CPython (GIL environment) of the spike/perf/python project:

    source spike/perf/scripts/spike_env.sh
    "$GRAPHMGR_SPIKE_VENV/bin/python" spike/perf/scripts/check_validity.py "$GRAPHMGR_SPIKE_DATA"/s10k-r5-c3 ...
    "$GRAPHMGR_SPIKE_VENV/bin/python" spike/perf/scripts/check_validity.py --sample 100000 "$GRAPHMGR_SPIKE_DATA"/s1m-*

Exit code 0 if every dataset passes.
"""

import argparse
import importlib.metadata
import json
import random
import re
import sys
import time
from pathlib import Path
from typing import Any

import jsonschema

# isort: split
from common import SEED

DRAFTS = {
    "draft-07": ("http://json-schema.org/draft-07/schema#", jsonschema.Draft7Validator),
    "draft-2020-12": ("https://json-schema.org/draft/2020-12/schema", jsonschema.Draft202012Validator),
}
ALLOWED_KEYWORDS = {
    "type",
    "properties",
    "required",
    "enum",
    "pattern",
    "additionalProperties",
    "minLength",
    "maximum",
    "items",
}
# Portable regex subset: anchors, ASCII character classes, literal characters, {n} and {n,m} quantifiers.
PORTABLE_PATTERN = re.compile(r"^\^(\[[0-9a-zA-Z.#@:-]+\]|[0-9a-zA-Z#@:-]|\{[0-9]+(,[0-9]+)?\})*\$$")


def check_schema_keywords(schema: Any, where: str, errors: list[str], top: bool = True) -> None:
    """Only the allowed keywords; "items" with a single schema; portable patterns; no $id, $ref, $defs."""
    for key, value in schema.items():
        if key == "$schema" and top:
            continue
        if key not in ALLOWED_KEYWORDS:
            errors.append(f"{where}: keyword {key!r} not allowed")
        elif key == "properties":
            for name, sub in value.items():
                check_schema_keywords(sub, f"{where}/{name}", errors, False)
        elif key == "items":
            if not isinstance(value, dict):
                errors.append(f"{where}: items must be a single schema")
            else:
                check_schema_keywords(value, f"{where}/items", errors, False)
        elif key == "pattern" and not PORTABLE_PATTERN.match(value):
            errors.append(f"{where}: pattern {value!r} outside the portable subset")


def load_validators(dataset: Path, errors: list[str]) -> dict[str, dict[str, Any]]:
    """{draft: {"node/<type>": validator, "edge/<type>": validator}}; checks the schemas on the way."""
    validators: dict[str, dict[str, Any]] = {}
    texts: dict[str, dict[str, dict[str, Any]]] = {}
    for draft, (uri, cls) in DRAFTS.items():
        validators[draft], texts[draft] = {}, {}
        for path in sorted((dataset / "schemas" / draft).glob("*/*.json")):
            name = f"{path.parent.name}/{path.stem}"
            schema = json.loads(path.read_bytes())
            if schema.get("$schema") != uri or jsonschema.validators.validator_for(schema) is not cls:
                errors.append(f"schemas/{draft}/{name}: $schema {schema.get('$schema')!r}")
            cls.check_schema(schema)
            check_schema_keywords(schema, f"schemas/{draft}/{name}", errors)
            validators[draft][name] = cls(schema)
            texts[draft][name] = {k: v for k, v in schema.items() if k != "$schema"}
    if texts["draft-07"] != texts["draft-2020-12"] or len(texts["draft-07"]) != 14:
        errors.append("schemas: the two copies differ beyond $schema or not 14 schemas per copy")
    return validators


def check_fixtures(dataset: Path, validators: dict[str, dict[str, Any]], errors: list[str]) -> int:
    cases = [json.loads(line) for line in (dataset / "fixtures/invalid-lines.jsonl").read_bytes().splitlines()]
    for case in cases:
        for draft, by_name in validators.items():
            verdict = "valid" if by_name[f"{case['kind']}/{case['schema']}"].is_valid(case["entity"]) else "invalid"
            if verdict != case["expected"]:
                errors.append(f"fixture {case['case']} ({draft}): {verdict}, expected {case['expected']}")
    return len(cases)


def selected_lines(dataset: Path, sample: int | None) -> tuple[int, list[tuple[str, set[int] | None]]]:
    """(total line count, [(shard, line numbers to check or None for all)]) from manifest.json."""
    manifest = json.loads((dataset / "manifest.json").read_bytes())
    shards = [(f["path"], f["lines"]) for f in manifest["files"] if f["path"].split("/")[0] in ("nodes", "edges")]
    total = sum(n for _, n in shards)
    if sample is None or sample >= total:
        return total, [(p, None) for p, _ in shards]
    picks = sorted(random.Random(f"{SEED}/{dataset.name}").sample(range(total), sample))
    result: list[tuple[str, set[int] | None]] = []
    start, k = 0, 0
    for path, n in shards:
        chosen = set()
        while k < len(picks) and picks[k] < start + n:
            chosen.add(picks[k] - start)
            k += 1
        if chosen:
            result.append((path, chosen))
        start += n
    return total, result


def check_dataset(dataset: Path, sample: int | None) -> bool:
    began = time.monotonic()
    errors: list[str] = []
    validators = load_validators(dataset, errors)
    fixtures = check_fixtures(dataset, validators, errors)
    total, plan = selected_lines(dataset, sample)
    checked = 0
    for shard, chosen in plan:
        kind = "node" if shard.startswith("nodes/") else "edge"
        with open(dataset / shard, "rb") as f:
            for number, line in enumerate(f):
                if chosen is not None and number not in chosen:
                    continue
                entity = json.loads(line)
                name = f"{kind}/{entity.get('type')}"
                for draft, by_name in validators.items():
                    validator = by_name.get(name)
                    if validator is None or not validator.is_valid(entity):
                        reason = "no schema" if validator is None else next(validator.iter_errors(entity)).message
                        errors.append(f"{shard}:{number + 1} ({draft}): {reason}")
                checked += 1
    mode = "every line" if sample is None or sample >= total else f"seeded sample of {sample}"
    print(
        f"{dataset.name}: {fixtures} fixture cases, {checked} of {total} lines ({mode}) x 2 schema copies, "
        f"{len(errors)} errors, {time.monotonic() - began:.1f} s"
    )
    for e in errors[:20]:
        print(f"  FAIL {e}")
    return not errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("datasets", nargs="+", type=Path, help="dataset directories")
    parser.add_argument("--sample", type=int, help="validate a seeded sample of this many lines per dataset")
    args = parser.parse_args()
    print(f"jsonschema {importlib.metadata.version('jsonschema')}")
    results = [check_dataset(d, args.sample) for d in args.datasets]
    print(f"{sum(results)} of {len(results)} datasets pass")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
