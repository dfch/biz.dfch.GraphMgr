# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2026 Ronald Rink, d-fens GmbH, https://d-fens.ch

"""Tests of the gate diagrams (feat-25-ci-foundation, REQ-006).

The tests render a small PlantUML source in the pinned container (Docker) in a temporary
diagrams/ folder: the gate passes after `--render`, and fails on a missing, a changed and
an orphaned SVG.
"""

from pathlib import Path

import diagrams
import pytest

SOURCE = "@startuml\nAlice -> Bob: hello\n@enduml\n"


def test_svg_names() -> None:
    folder = Path("diagrams/uc")
    assert diagrams.svg_for(folder / "x.usecase.puml") == folder / "x.usecase.svg"
    assert diagrams.svg_for(folder / "x.sequence.puml") == folder / "x.sequence.svg"
    assert diagrams.svg_for(Path("diagrams/refs/u.refs.puml")) == Path("diagrams/refs/u.svg")


@pytest.fixture
def folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A temporary repository root with diagrams/demo/a.puml."""
    monkeypatch.setattr(diagrams, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(diagrams, "DIAGRAMS", tmp_path / "diagrams")
    (tmp_path / "diagrams" / "demo").mkdir(parents=True)
    (tmp_path / "diagrams" / "demo" / "a.puml").write_text(SOURCE, encoding="utf-8")
    return tmp_path / "diagrams" / "demo"


def test_render_then_check(folder: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert diagrams.main([]) == 1
    assert "missing" in capsys.readouterr().out
    assert diagrams.main(["--render"]) == 0
    assert (folder / "a.svg").read_bytes().startswith(b"<svg")
    assert diagrams.main([]) == 0

    (folder / "a.svg").write_bytes((folder / "a.svg").read_bytes().replace(b"hello", b"hallo"))
    assert diagrams.main([]) == 1
    assert "out of date" in capsys.readouterr().out

    assert diagrams.main(["--render"]) == 0
    (folder / "orphan.svg").write_text("<svg/>", encoding="utf-8")
    assert diagrams.main([]) == 1
    assert "no source" in capsys.readouterr().out
