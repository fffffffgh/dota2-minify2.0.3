import io
import json
import os
import subprocess
import sys
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
import startup
from core import base, mods_shared, utils


ROOT = Path(__file__).resolve().parents[1]


def test_missing_mods_folder_reports_packaging_error(tmp_path, monkeypatch):
    monkeypatch.setattr(base, "mods_dir", str(tmp_path / "missing-mods"))

    with pytest.raises(FileNotFoundError, match="Required mods folder not found"):
        mods_shared.scan_mods()


def test_startup_log_contains_traceback_and_appends(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "executable", str(tmp_path / "app" / "Minify.exe"))

    first = startup._write_error_log("first failure\nTraceback")
    second = startup._write_error_log("second failure")

    assert first == second == str(tmp_path / "app" / "logs" / "startup.log")
    content = Path(first).read_text(encoding="utf-8")
    assert "first failure\nTraceback" in content
    assert "second failure" in content


def test_startup_log_falls_back_to_temp_if_install_is_read_only(tmp_path, monkeypatch):
    exe_dir = tmp_path / "protected"
    monkeypatch.setattr(sys, "executable", str(exe_dir / "Minify.exe"))
    monkeypatch.setattr(startup.tempfile, "gettempdir", lambda: str(tmp_path / "temp"))
    real_open = open

    def restricted_open(path, *args, **kwargs):
        if Path(path).is_relative_to(exe_dir):
            raise PermissionError("read only")
        return real_open(path, *args, **kwargs)

    monkeypatch.setattr(startup, "open", restricted_open, raising=False)
    log_path = startup._write_error_log("failure")

    assert log_path == str(tmp_path / "temp" / "Dota2-Minify" / "startup.log")
    assert "failure" in Path(log_path).read_text(encoding="utf-8")


def test_frozen_startup_supplies_missing_standard_streams(monkeypatch):
    with monkeypatch.context() as patch:
        patch.setattr(sys, "frozen", True, raising=False)
        patch.setattr(sys, "stdout", None)
        patch.setattr(sys, "stderr", None)
        patch.setattr(sys, "excepthook", sys.excepthook)

        startup.install_exception_handler()

        assert sys.excepthook is startup._handle_unhandled_exception
        assert sys.stdout is not None and sys.stderr is not None
        sys.stdout.write("test")
        sys.stderr.write("test")
        sys.stdout.close()
        sys.stderr.close()


def test_windows_error_uses_native_message_box(monkeypatch):
    message_box = Mock()
    ctypes = SimpleNamespace(windll=SimpleNamespace(user32=SimpleNamespace(MessageBoxW=message_box)))
    monkeypatch.setitem(sys.modules, "ctypes", ctypes)

    startup._show_windows_error("Cannot start")

    message_box.assert_called_once_with(None, "Cannot start", "Dota2-Minify", 0x10 | 0x40000)


@pytest.mark.parametrize(
    ("args", "shows_dialog"),
    [([], True), (["--host"], True), (["prelaunch", "dota2.exe"], False), (["patch"], False), (["--help"], False)],
)
def test_frozen_windows_errors_are_logged_without_blocking_cli(args, shows_dialog, monkeypatch):
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(sys, "argv", ["Minify.exe", *args])
    monkeypatch.setattr(sys, "__stderr__", io.StringIO())
    write_log = Mock(return_value="C:\\Minify\\logs\\startup.log")
    show_dialog = Mock()
    monkeypatch.setattr(startup, "_write_error_log", write_log)
    monkeypatch.setattr(startup, "_show_windows_error", show_dialog)

    try:
        raise RuntimeError("webview failed")
    except RuntimeError:
        startup._handle_unhandled_exception(*sys.exc_info())

    assert "RuntimeError: webview failed" in write_log.call_args.args[0]
    assert show_dialog.called is shows_dialog
    if shows_dialog:
        assert "webview failed" in show_dialog.call_args.args[0]
        assert "startup.log" in show_dialog.call_args.args[0]


def test_dialog_still_appears_when_no_log_can_be_written(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(sys, "argv", ["Minify.exe"])
    monkeypatch.setattr(sys, "executable", str(tmp_path / "protected" / "Minify.exe"))
    monkeypatch.setattr(sys, "__stderr__", None)
    monkeypatch.setattr(startup.tempfile, "gettempdir", lambda: str(tmp_path / "temp"))
    monkeypatch.setattr(startup, "open", Mock(side_effect=PermissionError("read-only")), raising=False)
    monkeypatch.setattr(startup, "_diagnostics_handler", None)
    show_dialog = Mock()
    monkeypatch.setattr(startup, "_show_windows_error", show_dialog)

    try:
        raise RuntimeError("startup error")
    except RuntimeError:
        startup._handle_unhandled_exception(*sys.exc_info())

    show_dialog.assert_called_once()
    assert "startup error" in show_dialog.call_args.args[0]
    assert "Could not write a startup log" in show_dialog.call_args.args[0]


def test_broken_diagnostics_handler_does_not_hide_startup_error(monkeypatch):
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(sys, "argv", ["Minify.exe"])
    monkeypatch.setattr(sys, "__stderr__", None)
    monkeypatch.setattr(startup, "_write_error_log", Mock(return_value="startup.log"))
    events = []

    def broken_reporter(*args):
        events.append("diagnostics")
        raise OSError("disk error")

    monkeypatch.setattr(startup, "_diagnostics_handler", broken_reporter)
    show_dialog = Mock(side_effect=lambda message: events.append("dialog"))
    monkeypatch.setattr(startup, "_show_windows_error", show_dialog)

    try:
        raise RuntimeError("original failure")
    except RuntimeError:
        startup._handle_unhandled_exception(*sys.exc_info())

    show_dialog.assert_called_once()
    assert "original failure" in show_dialog.call_args.args[0]
    assert events == ["dialog", "diagnostics"]


def test_existing_crashlog_still_creates_and_announces_debug_zip(tmp_path, monkeypatch):
    import ui
    from core import fs, log

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(base, "FROZEN", True)
    monkeypatch.setattr(base, "HEADLESS", False)
    (tmp_path / "logs").mkdir()
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "minify_config.json").write_text("{}", encoding="utf-8")
    alert = Mock()
    open_folder = Mock()
    monkeypatch.setattr(ui, "alert", alert)
    monkeypatch.setattr(fs, "open_thing", open_folder)

    try:
        raise RuntimeError("existing crash")
    except RuntimeError:
        log.write_crashlog()

    archives = list(tmp_path.glob("minify_debug_*.zip"))
    assert len(archives) == 1
    with zipfile.ZipFile(archives[0]) as archive:
        assert b"existing crash" in archive.read("logs/crashlog.txt")
    alert.assert_called_once_with("&heeeeeeeeeeeeeelp", archives[0].name)
    open_folder.assert_called_once_with(".")


def test_frozen_handler_survives_setup_system(monkeypatch):
    import conditions
    import core
    import helper
    from core import localization

    # setup_system imports migrations for their side effects. Do not run those
    # migrations against the source checkout while simulating a frozen build.
    monkeypatch.setattr(core, "migrations", SimpleNamespace(), raising=False)
    sentinel = Mock()
    monkeypatch.setattr(sys, "excepthook", sentinel)
    monkeypatch.setattr(base, "FROZEN", True)
    monkeypatch.setattr(base, "HEADLESS", False)
    monkeypatch.setattr(localization, "load_headless", lambda: None)
    monkeypatch.setattr(conditions, "is_dota_running", lambda *args: False)
    monkeypatch.setattr(conditions, "is_compiler_found", lambda: True)
    monkeypatch.setattr(conditions, "disable_workshop_mods", lambda: None)
    monkeypatch.setattr(helper, "bulk_exec_script", lambda *args: None)
    monkeypatch.setitem(sys.modules, "plugins", SimpleNamespace(initialize=lambda: None))

    utils.setup_system()

    assert sys.excepthook is sentinel


def test_run_app_reports_even_if_typer_replaces_excepthook(monkeypatch):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "excepthook", sys.excepthook)
    report = Mock()
    monkeypatch.setattr(startup, "_handle_unhandled_exception", report)

    def failing_app():
        sys.excepthook = lambda *args: None
        raise RuntimeError("startup failure")

    with pytest.raises(SystemExit) as error:
        startup.run_app(failing_app)

    assert error.value.code == 1
    assert report.call_args.args[0] is RuntimeError
    assert str(report.call_args.args[1]) == "startup failure"


def test_run_app_preserves_expected_cli_exit(monkeypatch):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    report = Mock()
    monkeypatch.setattr(startup, "_handle_unhandled_exception", report)

    with pytest.raises(SystemExit) as error:
        startup.run_app(lambda: sys.exit(2))

    assert error.value.code == 2
    report.assert_not_called()


def test_import_failure_before_gui_is_logged_without_console(tmp_path):
    app_dir = tmp_path / "app"
    app_dir.mkdir()
    script = """
import runpy
import sys
from pathlib import Path

source, executable, bundle = sys.argv[1:]
sys.path.insert(0, str(Path(source).parent))
sys.frozen = True
sys.executable = executable
sys._MEIPASS = bundle
sys.argv = [executable]
sys.stdout = sys.stderr = sys.__stderr__ = None
import startup
startup._show_windows_error = lambda message: None

class ImportFailure:
    def find_spec(self, fullname, path=None, target=None):
        if fullname == 'helper':
            raise ImportError('simulated early import failure')

sys.meta_path.insert(0, ImportFailure())
runpy.run_path(source, run_name='__main__')
"""
    result = subprocess.run(
        [sys.executable, "-c", script, str(ROOT / "Minify" / "__main__.py"), str(app_dir / "Minify.exe"), str(app_dir)],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=20,
    )

    assert result.returncode != 0
    log = (app_dir / "logs" / "startup.log").read_text(encoding="utf-8")
    assert "Traceback" in log
    assert "ImportError: simulated early import failure" in log


def test_frozen_hosted_ui_serves_requests_without_standard_streams(tmp_path):
    app_dir = tmp_path / "app"
    (app_dir / "config").mkdir(parents=True)
    (app_dir / "mods").mkdir()
    web_dir = app_dir / "web"
    web_dir.mkdir()
    (web_dir / "index.html").write_text("<!doctype html><title>Minify</title>", encoding="utf-8")
    steam_dir = tmp_path / "steam"
    for game in ("linuxsteamrt64/dota2", "win64/dota2.exe", "osx64/dota2.app/Contents/MacOS/dota2"):
        executable = steam_dir / "steamapps" / "common" / "dota 2 beta" / "game" / "bin" / game
        executable.parent.mkdir(parents=True, exist_ok=True)
        executable.touch()
    (app_dir / "config" / "minify_config.json").write_text(
        json.dumps({"steam_root": str(steam_dir), "steam_library": str(steam_dir)}), encoding="utf-8"
    )
    script = """
import json
import sys
import urllib.request

source, executable, web_dir = sys.argv[1:]
sys.path.insert(0, source)
sys.frozen = True
sys.executable = executable
sys._MEIPASS = source
sys.argv = [executable, '--host']
sys.stdout = sys.stderr = sys.__stderr__ = None
import startup
startup._show_windows_error = lambda message: None
startup.install_exception_handler()
from ui.app import _start_local_server, _stop_local_server

class Api:
    def get_version(self):
        return 'test-version'

server = _start_local_server(web_dir, Api())
try:
    url = f'http://127.0.0.1:{server.server_port}'
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(url + '/index.html', timeout=10) as response:
        assert b'<title>Minify</title>' in response.read()
    request = urllib.request.Request(
        url + '/api', data=json.dumps({'method': 'get_version'}).encode(),
        headers={'Content-Type': 'application/json'},
    )
    with opener.open(request, timeout=10) as response:
        assert json.load(response)['result'] == 'test-version'
finally:
    _stop_local_server(server)
"""
    result = subprocess.run(
        [sys.executable, "-c", script, str(ROOT / "Minify"), str(app_dir / "Minify.exe"), str(web_dir)],
        cwd=app_dir,
        capture_output=True,
        text=True,
        timeout=30,
    )

    startup_log = app_dir / "logs" / "startup.log"
    details = startup_log.read_text(encoding="utf-8") if startup_log.exists() else result.stderr
    assert result.returncode == 0, details


def test_steam_discovery_failure_during_import_is_logged_without_console(tmp_path):
    app_dir = tmp_path / "app"
    config_dir = app_dir / "config"
    config_dir.mkdir(parents=True)
    steam_dir = tmp_path / "empty-steam"
    steam_dir.mkdir()
    (config_dir / "minify_config.json").write_text(
        json.dumps({"steam_root": str(steam_dir), "steam_library": str(steam_dir)}), encoding="utf-8"
    )
    script = """
import runpy
import sys

source, executable, bundle = sys.argv[1:]
sys.path.insert(0, bundle)
sys.frozen = True
sys.executable = executable
sys._MEIPASS = bundle
sys.argv = [executable]
sys.stdout = sys.stderr = sys.__stderr__ = None
sys.modules['tkinter'] = None
import startup
startup._show_windows_error = lambda message: None
runpy.run_path(source, run_name='__main__')
"""
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            script,
            str(ROOT / "Minify" / "__main__.py"),
            str(app_dir / "Minify.exe"),
            str(ROOT / "Minify"),
        ],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=20,
    )

    assert result.returncode == 1
    details = (app_dir / "logs" / "startup.log").read_text(encoding="utf-8")
    assert "Could not select the Steam installation directory" in details
    assert "steam_root" in details and "steam_library" in details
    assert "ModuleNotFoundError" in details and "tkinter" in details
    assert "UnboundLocalError" not in details


@pytest.mark.parametrize(
    ("has_mods", "error"),
    [(False, "Required mods folder not found"), (True, "Web UI build file not found")],
)
def test_frozen_startup_failure_is_logged_without_console(tmp_path, has_mods, error):
    app_dir = tmp_path / "app"
    config_dir = app_dir / "config"
    config_dir.mkdir(parents=True)
    if has_mods:
        (app_dir / "mods").mkdir()
    steam = tmp_path / "steam"
    for game in ("linuxsteamrt64/dota2", "win64/dota2.exe", "osx64/dota2.app/Contents/MacOS/dota2"):
        executable = steam / "steamapps" / "common" / "dota 2 beta" / "game" / "bin" / game
        executable.parent.mkdir(parents=True, exist_ok=True)
        executable.touch()
    (config_dir / "minify_config.json").write_text(
        json.dumps({"steam_root": str(steam), "steam_library": str(steam)}), encoding="utf-8"
    )
    script = """
import runpy
import sys
import types

source, executable, bundle = sys.argv[1:]
sys.path.insert(0, bundle)
sys.frozen = True
sys.executable = executable
sys._MEIPASS = bundle
sys.argv = [executable]
sys.stdout = sys.stderr = sys.__stderr__ = None
sys.modules['core.migrations'] = types.ModuleType('core.migrations')
import startup
startup._show_windows_error = lambda message: None
runpy.run_path(source, run_name='__main__')
"""
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            script,
            str(ROOT / "Minify" / "__main__.py"),
            str(app_dir / "Minify.exe"),
            str(ROOT / "Minify"),
        ],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=20,
    )

    assert result.returncode == 1
    log = (app_dir / "logs" / "startup.log").read_text(encoding="utf-8")
    assert f"FileNotFoundError: {error}" in log
    if has_mods:
        # Errors after the logging system loads still produce the existing
        # debug ZIP, now without a second UI prompt or opening a file manager.
        debug_zips = list(app_dir.glob("minify_debug_*.zip"))
        assert len(debug_zips) == 1
        with zipfile.ZipFile(debug_zips[0]) as archive:
            assert {"logs/startup.log", "logs/unhandled.txt"}.issubset(archive.namelist())
            assert error.encode("utf-8") in archive.read("logs/unhandled.txt")
