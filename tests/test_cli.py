"""命令行骨架的冒烟测试：不依赖键盘输入。"""

from __future__ import annotations

import pytest

from optical_lab.presentation.cli import main


def test_list_shows_both_experiments(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--list"]) == 0
    out = capsys.readouterr().out
    assert "double-slit" in out
    assert "reflection" in out
    assert "双缝干涉" in out
    assert "反射定律" in out


def test_unknown_experiment_is_rejected() -> None:
    with pytest.raises(SystemExit) as excinfo:
        main(["nope"])
    assert excinfo.value.code == 2


def test_gui_double_slit_dispatches(monkeypatch: pytest.MonkeyPatch) -> None:
    import optical_lab.presentation.gui as gui

    captured: dict[str, object] = {}

    def fake_run(config, *, initial_key="reflection") -> None:
        captured["config"] = config
        captured["initial_key"] = initial_key

    monkeypatch.setattr(gui, "run_lab_app", fake_run)
    assert main(["--gui", "double-slit"]) == 0
    assert captured["initial_key"] == "double-slit"
