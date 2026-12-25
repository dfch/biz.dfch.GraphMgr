# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2026 Ronald Rink, d-fens GmbH, https://d-fens.ch

"""Gate check-workflows: the workflows are correct and each job runs one gate (REQ-005, REQ-006, REQ-007).

Two checks, both must pass:

1. The shape of each workflow (this script, PyYAML):
   * `permissions:` of the workflow is exactly `contents: read` (REQ-007);
   * each job has steps, and exactly one `run:` step, which is exactly `just <job id>`
     (one line, no other word, no expression), and <job id> is a recipe of the justfile
     (`just --summary`), so that the job name is the gate name (REQ-005);
   * the `name:` of a job, if it has one, is its id;
   * a `run:` step has only the keys `name`, `run` and `env`, and no step has `shell:`;
   * a workflow with the trigger `pull_request_target` (Phase 159) runs with the token and
     the cache of the base repository, so it must never check out the code of the pull
     request: no `actions/checkout` step of it may have a `ref:` or `repository:` derived
     from the head of the pull request (`head.sha`, `head.ref`, `head.repo`,
     `github.head_ref`, `refs/pull/...`) or `allow-unsafe-pr-checkout`, and each must set
     `persist-credentials: false`.
   The commit range of `commit-check` comes from the event payload of GitHub
   (commit_check.py), so its step needs no expression and no shell either.
2. actionlint with shellcheck in the pinned container ACTIONLINT_IMAGE of
   tools/versions.env, without network, with the repository mounted read-only. actionlint
   also reads the local actions and checks the `with:` inputs of `uses: ./...` steps.

Without workflow files the gate passes with the message "no workflows". This path is for
the fixture tests and for a repository without workflows; it is not a skip of this
repository, which has .github/workflows/ci.yml.

Usage: uv run --frozen python scripts/gates/check_workflows.py [--justfile FILE] [workflow ...]
  Without workflow files: .github/workflows/*.y(a)ml of the repository. Given files must be
  inside the repository (they are mounted into the container).
"""

import re
import subprocess
from pathlib import Path
from typing import Any

from _lib import (
    EXIT_ERROR,
    EXIT_FAIL,
    EXIT_PASS,
    REPO_ROOT,
    GateError,
    docker_command,
    load_yaml,
    main_wrapper,
    repo_versions,
    run,
    version,
    workflow_files,
)

RUN_PATTERN = re.compile(r"just ([a-z][a-z0-9-]*)")
RUN_STEP_KEYS = {"name", "run", "env"}
PERMISSIONS = {"contents": "read"}
PULL_REQUEST_TARGET = "pull_request_target"
CHECKOUT = "actions/checkout@"
# A `ref:` or `repository:` of a checkout that points to the code of the pull request.
HEAD_PATTERN = re.compile(r"head\.(sha|ref|repo)|head_ref|refs/pull/|merge_commit_sha", re.IGNORECASE)


def recipes_of(justfile: Path) -> set[str]:
    """Return the public recipes of the justfile."""
    try:
        output = subprocess.run(
            ["just", "--justfile", str(justfile), "--summary"], check=True, capture_output=True, text=True
        ).stdout
    except (OSError, subprocess.CalledProcessError) as error:
        raise GateError(f"cannot read the recipes with `just --summary`: {error}") from error
    recipes = set(output.split())
    if not recipes:
        raise GateError(f"{justfile} has no recipe")
    return recipes


def triggers_of(data: dict[Any, Any]) -> set[str]:
    """Return the event names of the `on:` of a workflow (YAML 1.1 reads the key `on` as True)."""
    on = data.get("on", data.get(True))
    if isinstance(on, str):
        return {on}
    if isinstance(on, (list, dict)):
        return {str(name) for name in on}
    return set()


def checkout_problems(place: str, step: dict[Any, Any]) -> list[str]:
    """Check one `actions/checkout` step of a pull_request_target workflow."""
    options = step.get("with") if isinstance(step.get("with"), dict) else {}
    problems: list[str] = []
    for key in ("ref", "repository"):
        value = options.get(key)
        if value is not None and HEAD_PATTERN.search(str(value)):
            problems.append(
                f"{place}: a {PULL_REQUEST_TARGET} workflow must not check out the pull request "
                f"(`{key}: {value}`); check out the default branch, without `ref:`"
            )
    if str(options.get("allow-unsafe-pr-checkout", "false")).lower() != "false":
        problems.append(f"{place}: a {PULL_REQUEST_TARGET} workflow must not set `allow-unsafe-pr-checkout`")
    if str(options.get("persist-credentials", "true")).lower() != "false":
        problems.append(f"{place}: a {PULL_REQUEST_TARGET} workflow must set `persist-credentials: false`")
    return problems


def job_problems(where: str, job_id: str, job: Any, recipes: set[str], pull_request_target: bool = False) -> list[str]:
    """Check one job of a workflow."""
    if not isinstance(job, dict):
        return [f"{where}: the job is not a mapping"]
    problems: list[str] = []
    if "name" in job and job["name"] != job_id:
        problems.append(f"{where}: `name:` is {job['name']!r}, but the job name must be the gate name {job_id!r}")
    steps = job.get("steps")
    if not isinstance(steps, list) or not steps:
        return [*problems, f"{where}: the job has no steps (each job runs one `just <recipe>`)"]
    runs: list[str] = []
    for index, step in enumerate(steps, start=1):
        place = f"{where}, step {index}"
        if not isinstance(step, dict):
            problems.append(f"{place}: the step is not a mapping")
            continue
        if "shell" in step:
            problems.append(f"{place}: the step has a `shell:` key")
        if pull_request_target and str(step.get("uses", "")).startswith(CHECKOUT):
            problems += checkout_problems(place, step)
        if "run" not in step:
            continue
        extra = sorted(set(map(str, step)) - RUN_STEP_KEYS)
        if extra:
            problems.append(f"{place}: a `run:` step may only have {sorted(RUN_STEP_KEYS)}, not {extra}")
        command = step["run"]
        if not isinstance(command, str):
            problems.append(f"{place}: `run:` is not a text")
            continue
        runs.append(command.rstrip("\n"))
    if len(runs) != 1:
        problems.append(f"{where}: the job has {len(runs)} `run:` steps, but each job runs exactly one gate")
    else:
        match = RUN_PATTERN.fullmatch(runs[0])
        if not match:
            problems.append(f"{where}: `run:` is {runs[0]!r}, but it must be exactly `just {job_id}`")
        elif match.group(1) != job_id:
            problems.append(f"{where}: `run:` is {runs[0]!r}, but the job {job_id!r} must run `just {job_id}`")
        elif job_id not in recipes:
            problems.append(f"{where}: the recipe {job_id!r} is not in the justfile")
    return problems


def workflow_problems(path: Path, recipes: set[str]) -> tuple[int, list[str]]:
    """Check one workflow. Return the number of jobs and the problems."""
    data = load_yaml(path)
    path = path.relative_to(REPO_ROOT) if path.is_relative_to(REPO_ROOT) else path
    if not isinstance(data, dict):
        return 0, [f"{path}: the workflow is not a mapping"]
    problems: list[str] = []
    if data.get("permissions") != PERMISSIONS:
        problems.append(f"{path}: `permissions:` is {data.get('permissions')!r}, but it must be {PERMISSIONS!r}")
    jobs = data.get("jobs")
    if not isinstance(jobs, dict) or not jobs:
        return 0, [*problems, f"{path}: the workflow has no jobs"]
    pull_request_target = PULL_REQUEST_TARGET in triggers_of(data)
    for job_id, job in jobs.items():
        problems += job_problems(f"{path}: job {job_id!r}", str(job_id), job, recipes, pull_request_target)
    return len(jobs), problems


def actionlint(files: list[Path]) -> int:
    """Run actionlint with shellcheck in the pinned container on the files (relative to the root)."""
    image = version(repo_versions(), "ACTIONLINT_IMAGE")
    docker = docker_command()
    names = [path.resolve().relative_to(REPO_ROOT).as_posix() for path in files]
    command = [*docker, "run", "--rm", "--network", "none", "-v", f"{REPO_ROOT}:/repo:ro", "-w", "/repo", image]
    return run([*command, *names])


def main(argv: list[str]) -> int:
    justfile = REPO_ROOT / "justfile"
    args = list(argv)
    if args[:1] == ["--justfile"]:
        if len(args) < 2:
            print("usage: check_workflows.py [--justfile FILE] [workflow ...]")
            return EXIT_ERROR
        justfile = Path(args[1])
        args = args[2:]
    files = [Path(name).resolve() for name in args] if args else workflow_files(REPO_ROOT)
    if not files:
        print("check-workflows: no workflows in .github/workflows/ (nothing to check yet)")
        return EXIT_PASS
    for path in files:
        if not path.is_file():
            raise GateError(f"{path} does not exist")
        if not path.is_relative_to(REPO_ROOT):
            raise GateError(f"{path} is not inside the repository")

    recipes = recipes_of(justfile)
    problems: list[str] = []
    jobs = 0
    for path in files:
        count, found = workflow_problems(path, recipes)
        jobs += count
        problems += found
    for problem in problems:
        print(f"FAIL  {problem}")
    print(f"check-workflows: {len(files)} workflow(s), {jobs} job(s), {len(problems)} problem(s) in the shape")

    lint = actionlint(files)
    print(f"check-workflows: actionlint exit code {lint}")
    return EXIT_FAIL if problems or lint != 0 else EXIT_PASS


if __name__ == "__main__":
    main_wrapper(main)
