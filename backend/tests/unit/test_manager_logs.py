from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))

from manager.logs.writer import write_view  # noqa: E402


def test_write_view_updates_run_and_current_view(tmp_path: Path, monkeypatch) -> None:
    from manager.logs import paths as log_paths  # noqa: E402

    monkeypatch.setattr(log_paths, "LOG_ROOT", tmp_path)
    monkeypatch.setattr("manager.logs.writer.current_view_path", log_paths.current_view_path)
    monkeypatch.setattr("manager.logs.writer.run_view_path", log_paths.run_view_path)

    current = write_view("test", "run-001", ["line 1", "line 2"])

    assert current == tmp_path / "test" / "view.log"
    assert current.read_text(encoding="utf-8") == "line 1\nline 2\n"
    assert (tmp_path / "test" / "run-001" / "view.log").read_text(
        encoding="utf-8"
    ) == "line 1\nline 2\n"

