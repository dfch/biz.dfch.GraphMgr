# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2026 Ronald Rink, d-fens GmbH, https://d-fens.ch

"""Gate check-pins: every pin is exact and equal to tools/versions.env (REQ-004, REQ-006, REQ-007).

tools/versions.env is the single source of the tool versions. The gate scripts read it;
this gate compares the files that cannot read it. It reports a finding for each of these:

tools/versions.env
  * a required key is missing; a *_VERSION is not an exact version (1.2 or 1.2.3); an
    *_IMAGE is not `<name>:<tag>@sha256:<64 hex>`.

Files that repeat a version (each must exist)
  * global.json: `sdk.version` is not DOTNET_SDK_VERSION;
  * .python-version: the version is not PYTHON_VERSION;
  * .pre-commit-config.yaml: `minimum_pre_commit_version` is not PRE_COMMIT_VERSION.

.github/workflows/*.y(a)ml and .github/actions/*/action.y(a)ml (none is fine: "nothing to
compare"; this path is for the fixture trees and for a repository without workflows)
  * a `uses:` that is not a local action (`./...`), not `docker://...@sha256:<64 hex>`, and
    not `<owner>/<name>[/<path>]@<40 hex>` with the comment `# <owner>/<name>[/<path>] <tag>`
    on the same line;
  * a `uses:` that the line check and the YAML do not both see (for example a `uses:` over
    two lines);
  * a setup action (SETUP_INPUTS) without its version input, with a version that is not a
    quoted text equal to tools/versions.env, or with a file input that is not the file
    of this repository (for example `global-json-file: global.json`);
  * an action input whose name has `version` and that the gate cannot compare (an unknown
    setup action, an unknown input, an expression);
  * an input of a local action (`inputs:` of action.yml) whose name has `version` and whose
    `default:` is not the value of tools/versions.env (LOCAL_INPUTS).

Text pins (.github/, scripts/ without scripts/gates/fixtures/, the justfile and
.pre-commit-config.yaml)
  * `<tool>==<version>` of a tool of TEXT_PINS (for example `rust-just==<version>` in an
    install step) with another version than tools/versions.env;
  * a container image `<name>:<tag>` in scripts/ or the justfile without `@sha256:<64 hex>`.

Usage: uv run --frozen python scripts/gates/check_pins.py [--root DIR]
  --root: the folder to check (default: the repository; the tests use fixture trees).
"""

import json
import os
import re
from collections import Counter
from pathlib import Path
from typing import Any

from _lib import (
    EXIT_ERROR,
    EXIT_FAIL,
    EXIT_PASS,
    REPO_ROOT,
    VERSIONS_FILE,
    GateError,
    action_files,
    load_yaml,
    main_wrapper,
    read_versions,
    workflow_files,
)

REQUIRED_KEYS = (
    "DOTNET_SDK_VERSION",
    "PYTHON_VERSION",
    "UV_VERSION",
    "JUST_VERSION",
    "PRE_COMMIT_VERSION",
    "SPECMGR_VERSION",
    "REUSE_VERSION",
    "ZIZMOR_VERSION",
    "ACTIONLINT_IMAGE",
    "GITLEAKS_IMAGE",
    "PLANTUML_IMAGE",
)
EXACT_VERSION = re.compile(r"[0-9]+(?:\.[0-9]+){1,3}")
DIGEST = r"@sha256:[0-9a-f]{64}"
PINNED_IMAGE = re.compile(r"[a-z0-9][a-z0-9._/-]*:[A-Za-z0-9_][A-Za-z0-9._-]*" + DIGEST)

# The setup actions: input -> ("version", <key of tools/versions.env>) or ("file", <path>).
# Each action needs one of its inputs (an action without a version installs the latest).
SETUP_INPUTS: dict[str, dict[str, tuple[str, str]]] = {
    "astral-sh/setup-uv": {"version": ("version", "UV_VERSION"), "python-version": ("version", "PYTHON_VERSION")},
    "actions/setup-dotnet": {
        "dotnet-version": ("version", "DOTNET_SDK_VERSION"),
        "global-json-file": ("file", "global.json"),
    },
    "actions/setup-python": {
        "python-version": ("version", "PYTHON_VERSION"),
        "python-version-file": ("file", ".python-version"),
    },
    "extractions/setup-just": {"just-version": ("version", "JUST_VERSION")},
}
# The inputs of a setup action that alone pin the tool (one of them must be there).
SETUP_REQUIRED: dict[str, set[str]] = {
    "astral-sh/setup-uv": {"version"},
    "actions/setup-dotnet": {"dotnet-version", "global-json-file"},
    "actions/setup-python": {"python-version", "python-version-file"},
    "extractions/setup-just": {"just-version"},
}
# The version inputs of the local actions (.github/actions/*/action.yml): input -> key.
LOCAL_INPUTS: dict[str, str] = {
    "dotnet-version": "DOTNET_SDK_VERSION",
    "python-version": "PYTHON_VERSION",
    "uv-version": "UV_VERSION",
    "just-version": "JUST_VERSION",
    "pre-commit-version": "PRE_COMMIT_VERSION",
    "specmgr-version": "SPECMGR_VERSION",
}
# `<tool>==<version>` in a text: the tool (without extras) -> key.
TEXT_PINS: dict[str, str] = {
    "rust-just": "JUST_VERSION",
    "pre-commit": "PRE_COMMIT_VERSION",
    "biz-dfch-specmgr": "SPECMGR_VERSION",
    "reuse": "REUSE_VERSION",
    "zizmor": "ZIZMOR_VERSION",
}

VERSION_INPUT = re.compile(r"(^|[-_])version([-_]|$)", re.IGNORECASE)
USES_LINE = re.compile(r"^\s*(?:-\s+)?uses:\s*(\S+)[ \t]*(?:#(.*))?$")
USES_ACTION = re.compile(r"(?P<name>[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_./-]+)?)@(?P<sha>[0-9a-f]{40})")
USES_COMMENT = re.compile(r"\s*(?P<name>[A-Za-z0-9_./-]+) (?P<tag>[A-Za-z0-9][A-Za-z0-9._-]*)\s*")
TEXT_PIN = re.compile(
    r"(?<![\w.-])(" + "|".join(map(re.escape, TEXT_PINS)) + r")(?:\[[\w,.-]+\])?==([0-9][^\s\"'`,;)]*)"
)
IMAGE_REF = re.compile(
    r"(?<![\w./:@-])([a-z0-9][a-z0-9._-]*(?:/[a-z0-9][a-z0-9._-]*)+):([A-Za-z0-9_][A-Za-z0-9._-]{0,127})(@sha256:[0-9a-f]{64})?"
)
# The folders under scripts/ that the text checks skip: the examples of the gate tests
# have wrong pins on purpose, and the build output and caches are not sources.
SKIPPED_DIRS = {"fixtures", "__pycache__", "bin", "obj", ".pytest_cache"}


def check_versions(versions: dict[str, str]) -> list[str]:
    """Check the keys and the form of the values of tools/versions.env."""
    problems = [f"{VERSIONS_FILE}: {key} is missing" for key in REQUIRED_KEYS if key not in versions]
    for key, value in versions.items():
        if key.endswith("_VERSION") and not EXACT_VERSION.fullmatch(value):
            problems.append(f"{VERSIONS_FILE}: {key}={value} is not an exact version")
        if key.endswith("_IMAGE") and not PINNED_IMAGE.fullmatch(value):
            problems.append(f"{VERSIONS_FILE}: {key}={value} is not `<name>:<tag>@sha256:<64 hex>`")
    return problems


def compare(where: str, found: object, versions: dict[str, str], key: str) -> list[str]:
    """Compare one value with tools/versions.env."""
    if key not in versions:
        return []  # check_versions reports the missing key
    if found != versions[key]:
        return [f"{where} is {found!r}, but {key} in {VERSIONS_FILE} is {versions[key]!r}"]
    return []


def check_repeated(root: Path, versions: dict[str, str]) -> list[str]:
    """Check global.json, .python-version and .pre-commit-config.yaml."""
    problems: list[str] = []
    global_json = root / "global.json"
    try:
        sdk = (json.loads(global_json.read_text(encoding="utf-8")).get("sdk") or {}).get("version")
    except (OSError, ValueError, AttributeError) as error:
        raise GateError(f"cannot read {global_json}: {error}") from error
    problems += compare("global.json: sdk.version", sdk, versions, "DOTNET_SDK_VERSION")

    python_file = root / ".python-version"
    try:
        lines = [line.strip() for line in python_file.read_text(encoding="utf-8").splitlines()]
    except OSError as error:
        raise GateError(f"cannot read {python_file}: {error}") from error
    pins = [line for line in lines if line and not line.startswith("#")]
    if len(pins) != 1:
        problems.append(f".python-version: expected exactly one version line, found {len(pins)}")
    else:
        problems += compare(".python-version", pins[0], versions, "PYTHON_VERSION")

    config = load_yaml(root / ".pre-commit-config.yaml")
    minimum = config.get("minimum_pre_commit_version") if isinstance(config, dict) else None
    problems += compare(".pre-commit-config.yaml: minimum_pre_commit_version", minimum, versions, "PRE_COMMIT_VERSION")
    return problems


def check_uses_text(where: str, value: str, comment: str | None) -> list[str]:
    """Check the text of one `uses:` and its comment."""
    value = value.strip("\"'")
    if value.startswith("./"):
        return []
    if value.startswith("docker://"):
        return [] if re.search(DIGEST + "$", value) else [f"{where}: `uses: {value}` has no digest (@sha256:...)"]
    match = USES_ACTION.fullmatch(value)
    if not match:
        return [f"{where}: `uses: {value}` is not pinned to a full commit SHA (40 hex characters)"]
    name = match.group("name")
    if comment is None:
        return [f"{where}: `uses: {value}` has no comment `# {name} <tag>`"]
    note = USES_COMMENT.fullmatch(comment)
    if not note or note.group("name") != name:
        return [f"{where}: the comment `#{comment}` must be `# {name} <tag>`"]
    return []


def check_with(
    where: str, action: str, inputs: Any, local_defaults: dict[str, Any], versions: dict[str, str]
) -> list[str]:
    """Check the `with:` inputs of one step that uses an action."""
    problems: list[str] = []
    inputs = inputs if isinstance(inputs, dict) else {}
    known = SETUP_INPUTS.get(action, {})
    if action.split("/")[-1].startswith("setup-") and action not in SETUP_INPUTS and not action.startswith("./"):
        problems.append(
            f"{where}: {action} is a setup action that check_pins.py does not know (add it to SETUP_INPUTS)"
        )
    if action in SETUP_REQUIRED and not SETUP_REQUIRED[action] & set(inputs):
        wanted = " or ".join(sorted(SETUP_REQUIRED[action]))
        problems.append(f"{where}: {action} has no input {wanted} (without it, the action installs the latest version)")
    for name, value in inputs.items():
        name = str(name)
        rule = known.get(name)
        if action.startswith("./"):
            if VERSION_INPUT.search(name):
                key = LOCAL_INPUTS.get(name)
                if key is None:
                    problems.append(f"{where}: the input `{name}` of {action} has a version that the gate cannot check")
                else:
                    problems += version_value(f"{where}: `{name}`", value, local_defaults, versions, key)
            continue
        if rule is None:
            if VERSION_INPUT.search(name):
                problems.append(f"{where}: the input `{name}` of {action} has a version that the gate cannot check")
            continue
        kind, target = rule
        if kind == "file":
            if value != target:
                problems.append(f"{where}: `{name}` of {action} is {value!r}, but it must be {target!r}")
        else:
            problems += version_value(f"{where}: `{name}` of {action}", value, local_defaults, versions, target)
    return problems


def version_value(
    where: str, value: Any, local_defaults: dict[str, Any], versions: dict[str, str], key: str
) -> list[str]:
    """Check a version input: a quoted text equal to versions.env, or `${{ inputs.<x> }}` of a checked input."""
    if not isinstance(value, str):
        return [f"{where} must be a quoted text ({value!r})"]
    reference = re.fullmatch(r"\$\{\{\s*inputs\.([A-Za-z0-9_-]+)\s*\}\}", value)
    if reference:
        name = reference.group(1)
        if LOCAL_INPUTS.get(name) != key or name not in local_defaults:
            return [f"{where} is {value}, but the action has no input `{name}` with the default {key}"]
        return []  # check_local_inputs compares the default
    if "${{" in value:
        return [f"{where} is the expression {value}, which the gate cannot compare"]
    return compare(where, value, versions, key)


def steps_of(path: Path, data: Any) -> list[tuple[str, dict[Any, Any]]]:
    """Return (place, step) for each step of a workflow or of a composite action, and the reusable workflows."""
    if not isinstance(data, dict):
        raise GateError(f"{path}: the file is not a YAML mapping")
    result: list[tuple[str, dict[Any, Any]]] = []
    if isinstance(data.get("jobs"), dict):
        for job_id, job in data["jobs"].items():
            if not isinstance(job, dict):
                raise GateError(f"{path}: job {job_id!r} is not a mapping")
            if "uses" in job:
                result.append((f"job {job_id!r}", {"uses": job["uses"], "with": job.get("with")}))
            for index, step in enumerate(job.get("steps") or [], start=1):
                if isinstance(step, dict):
                    result.append((f"job {job_id!r}, step {index}", step))
    runs = data.get("runs")
    if isinstance(runs, dict):
        for index, step in enumerate(runs.get("steps") or [], start=1):
            if isinstance(step, dict):
                result.append((f"step {index}", step))
    return result


def check_local_inputs(path: Path, data: Any, versions: dict[str, str]) -> tuple[dict[str, Any], list[str]]:
    """Check the `inputs:` of a local action. Return the defaults and the problems."""
    problems: list[str] = []
    defaults: dict[str, Any] = {}
    inputs = data.get("inputs") if isinstance(data, dict) else None
    if not isinstance(inputs, dict):
        return defaults, problems
    for name, spec in inputs.items():
        name = str(name)
        if not VERSION_INPUT.search(name):
            continue
        default = spec.get("default") if isinstance(spec, dict) else None
        defaults[name] = default
        key = LOCAL_INPUTS.get(name)
        if key is None:
            problems.append(
                f"{path}: the input `{name}` has a version that the gate cannot check (add it to LOCAL_INPUTS)"
            )
        else:
            problems += version_value(f"{path}: the default of the input `{name}`", default, {}, versions, key)
    return defaults, problems


def check_github_file(path: Path, root: Path, versions: dict[str, str]) -> tuple[int, list[str]]:
    """Check one workflow or local action. Return the number of `uses:` and the problems."""
    relative = path.relative_to(root)
    problems: list[str] = []
    text_uses: list[str] = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        match = USES_LINE.match(line)
        if match:
            text_uses.append(match.group(1).strip("\"'"))
            problems += check_uses_text(f"{relative}:{number}", match.group(1), match.group(2))
    data = load_yaml(path)
    steps = steps_of(relative, data)
    yaml_uses = [str(step["uses"]) for _, step in steps if "uses" in step]
    if Counter(text_uses) != Counter(yaml_uses):
        problems.append(f"{relative}: the `uses:` lines and the YAML differ; write each `uses:` on one line")
    defaults: dict[str, Any] = {}
    if path.name in ("action.yml", "action.yaml"):
        defaults, found = check_local_inputs(relative, data, versions)
        problems += found
    for place, step in steps:
        if "uses" not in step:
            continue
        action = str(step["uses"]).split("@", 1)[0]
        if not action.startswith("./"):
            action = "/".join(action.split("/")[:2])
        problems += check_with(f"{relative}, {place}", action, step.get("with"), defaults, versions)
    return len(yaml_uses), problems


def text_files(root: Path) -> list[Path]:
    """Return the files of the text checks: .github/, scripts/ (without SKIPPED_DIRS), justfile, pre-commit."""
    files: list[Path] = []
    for top in (root / ".github", root / "scripts"):
        for folder, dirs, names in os.walk(top):
            dirs[:] = sorted(d for d in dirs if d not in SKIPPED_DIRS)
            files += [Path(folder) / name for name in sorted(names)]
    files += [path for path in (root / "justfile", root / ".pre-commit-config.yaml") if path.is_file()]
    return files


def check_text(root: Path, versions: dict[str, str]) -> tuple[int, list[str]]:
    """Check the `<tool>==<version>` pins and the container images in the text files."""
    problems: list[str] = []
    count = 0
    for path in text_files(root):
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except UnicodeDecodeError:
            continue
        relative = path.relative_to(root)
        images = relative.parts[0] != ".github" and relative.name != ".pre-commit-config.yaml"
        for number, line in enumerate(lines, start=1):
            for match in TEXT_PIN.finditer(line):
                count += 1
                problems += compare(
                    f"{relative}:{number}: {match.group(1)}=={match.group(2)}",
                    match.group(2),
                    versions,
                    TEXT_PINS[match.group(1)],
                )
            if not images:
                continue
            for match in IMAGE_REF.finditer(line):
                count += 1
                if not match.group(3):
                    problems.append(f"{relative}:{number}: the image {match.group(1)}:{match.group(2)} has no digest")
    return count, problems


def main(argv: list[str]) -> int:
    root = REPO_ROOT
    if argv[:1] == ["--root"] and len(argv) == 2:
        root = Path(argv[1]).resolve()
    elif argv:
        print("usage: check_pins.py [--root DIR]")
        return EXIT_ERROR

    versions = read_versions(root / VERSIONS_FILE)
    problems = check_versions(versions)
    problems += check_repeated(root, versions)
    print(
        f"check-pins: {VERSIONS_FILE} has {len(versions)} keys; compared global.json, .python-version, "
        ".pre-commit-config.yaml"
    )

    github = [*workflow_files(root), *action_files(root)]
    if not github:
        print("check-pins: no workflow and no local action in .github/ (nothing to compare)")
    uses = 0
    for path in github:
        count, found = check_github_file(path, root, versions)
        uses += count
        problems += found
    texts, found = check_text(root, versions)
    problems += found
    print(f"check-pins: {len(github)} workflow/action file(s), {uses} `uses:`, {texts} text pin(s) and image(s)")

    for problem in problems:
        print(f"FAIL  {problem}")
    print(f"failed: {len(problems)}")
    return EXIT_FAIL if problems else EXIT_PASS


if __name__ == "__main__":
    main_wrapper(main)
