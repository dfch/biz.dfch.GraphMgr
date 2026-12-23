# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2026 Ronald Rink, d-fens GmbH, https://d-fens.ch

"""Gate diagrams: the committed SVG renders of diagrams/**/*.puml are complete and up to date (REQ-006).

The gate is a report and not a required check until GitHub issue #22 has rendered
diagrams/uc/*.puml (feat-25-ci-foundation, REQ-006).

Each PlantUML source has its render next to it:

    diagrams/<dir>/<name>.puml       -> diagrams/<dir>/<name>.svg
    diagrams/<dir>/<uuid>.refs.puml  -> diagrams/<dir>/<uuid>.svg   (the specmgr name of a reference diagram)

The renderer is the pinned container PLANTUML_IMAGE of tools/versions.env, without
network and with the security profile SANDBOX (no !include from the network). The image
fixes PlantUML, Java and the fonts, so every computer and CI make the same bytes; only
then can the gate compare the bytes. Line endings are compared as LF. PNG renders are not
checked.

Usage: uv run --frozen python scripts/gates/diagrams.py [--render]
  Without --render (the gate): change nothing; exit 1 if an SVG is missing, out of date or
  has no source. With --render (`just render-diagrams`, not a gate): write the SVGs again
  and remove the SVGs that have no source.
"""

import subprocess
from pathlib import Path

from _lib import (
    EXIT_ERROR,
    EXIT_FAIL,
    EXIT_PASS,
    REPO_ROOT,
    GateError,
    docker_command,
    main_wrapper,
    repo_versions,
    version,
)

DIAGRAMS = REPO_ROOT / "diagrams"


def svg_for(source: Path) -> Path:
    """Return the path of the SVG render of a PlantUML source."""
    stem = source.name.removesuffix(".puml").removesuffix(".refs")
    return source.with_name(f"{stem}.svg")


def render(docker: list[str], image: str, source: Path) -> bytes:
    """Render one PlantUML source to SVG in the pinned container; return the bytes with LF line endings."""
    command = [
        *docker,
        "run",
        "--rm",
        "-i",
        "--network",
        "none",
        "-e",
        "PLANTUML_SECURITY_PROFILE=SANDBOX",
        image,
        "-tsvg",
        "-failfast2",
        "-pipe",
    ]
    result = subprocess.run(command, input=source.read_bytes(), capture_output=True)
    if result.returncode != 0 or not result.stdout:
        message = result.stderr.decode("utf-8", "replace").strip()
        raise GateError(f"render failed: {source.relative_to(REPO_ROOT)}: {message}")
    return result.stdout.replace(b"\r\n", b"\n")


def main(argv: list[str]) -> int:
    if argv not in ([], ["--render"]):
        print("usage: diagrams.py [--render]")
        return EXIT_ERROR
    write = argv == ["--render"]
    sources = sorted(DIAGRAMS.rglob("*.puml"))
    if not sources:
        print("diagrams: no PlantUML source in diagrams/")
        return EXIT_ERROR
    image = version(repo_versions(), "PLANTUML_IMAGE")
    docker = docker_command()
    expected = {svg_for(source) for source in sources}
    if len(expected) != len(sources):
        raise GateError("two PlantUML sources have the same SVG name")

    findings = 0
    for source in sources:
        svg = svg_for(source)
        name = svg.relative_to(REPO_ROOT)
        rendered = render(docker, image, source)
        current = svg.read_bytes().replace(b"\r\n", b"\n") if svg.is_file() else None
        if current == rendered:
            print(f"ok          {name}")
        elif write:
            svg.write_bytes(rendered)
            print(f"rendered    {name}")
        else:
            print(f"{'missing' if current is None else 'out of date':<11} {name} (from {source.name})")
            findings += 1
    for svg in sorted(DIAGRAMS.rglob("*.svg")):
        if svg in expected:
            continue
        if write:
            svg.unlink()
            print(f"removed     {svg.relative_to(REPO_ROOT)}")
        else:
            print(f"no source   {svg.relative_to(REPO_ROOT)}")
            findings += 1

    print(f"diagrams: {len(sources)} source(s), {findings} finding(s)")
    if findings:
        print("The renders are out of date. Run `just render-diagrams` and commit the SVGs.")
        return EXIT_FAIL
    return EXIT_PASS


if __name__ == "__main__":
    main_wrapper(main)
