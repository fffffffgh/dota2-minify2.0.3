import platform
import runpy
import sys
from pathlib import Path
from unittest.mock import Mock

import build
import pytest


ROOT = Path(__file__).resolve().parents[1]


def test_build_rejects_missing_mods_before_packaging(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(build, "MINIFY_DIR", tmp_path)
    monkeypatch.setattr(sys, "argv", ["build.py", "--skip-npm", "--skip-pyinstaller"])
    run_pyinstaller = Mock()
    monkeypatch.setattr(build, "run_pyinstaller", run_pyinstaller)

    with pytest.raises(SystemExit) as error:
        build.main()

    assert error.value.code == 1
    assert "required Minify/mods directory is missing" in capsys.readouterr().out
    run_pyinstaller.assert_not_called()


def test_pyinstaller_build_rejects_missing_web_ui(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(build, "WEB_DIR", tmp_path / "web")
    run = Mock()
    monkeypatch.setattr(build.subprocess, "run", run)

    with pytest.raises(SystemExit) as error:
        build.run_pyinstaller()

    assert error.value.code == 1
    assert "Web UI build is missing" in capsys.readouterr().out
    run.assert_not_called()


def test_pyinstaller_build_runs_with_frontend(tmp_path, monkeypatch):
    web = tmp_path / "web"
    (web / "dist").mkdir(parents=True)
    (web / "dist" / "index.html").write_text("<html></html>", encoding="utf-8")
    monkeypatch.setattr(build, "WEB_DIR", web)
    run = Mock(return_value=Mock(returncode=0))
    monkeypatch.setattr(build.subprocess, "run", run)

    build.run_pyinstaller()

    run.assert_called_once()
    assert str(build.SPEC_FILE) in run.call_args.args[0]


def test_direct_spec_build_also_rejects_missing_web_ui(tmp_path, monkeypatch):
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    monkeypatch.setattr(sys, "path", sys.path[:])
    monkeypatch.setattr(platform, "system", lambda: "Linux")

    with pytest.raises(SystemExit, match="Web UI build is missing"):
        runpy.run_path(str(ROOT / "scripts" / "Minify.spec"), init_globals={"SPECPATH": str(scripts)})
