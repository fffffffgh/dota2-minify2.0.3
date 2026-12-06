import sys
import webbrowser
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock

import pytest
import ui.app as ui_app
from core import base


@pytest.fixture
def launch_setup(tmp_path, monkeypatch):
    index = tmp_path / "index.html"
    index.write_text("<html></html>", encoding="utf-8")
    monkeypatch.setattr(base, "dist_index", str(index))
    monkeypatch.setattr(base, "is_win", False)
    monkeypatch.setattr(ui_app.utils, "read_states", lambda: {})
    api = Mock()
    api.config_service.extract_bg_color.return_value = "#ffffff"
    monkeypatch.setattr(ui_app, "Api", lambda: api)
    window = Mock()
    # The real webview event implements += to register the resize callback.
    window.events.resized = Event()
    create_window = Mock(return_value=window)
    start = Mock()
    browser = Mock()
    monkeypatch.setattr(ui_app.webview, "create_window", create_window)
    monkeypatch.setattr(ui_app.webview, "start", start)
    monkeypatch.setattr(ui_app, "_open_in_browser", browser)
    return SimpleNamespace(
        index=index, api=api, window=window, create_window=create_window, start=start, browser=browser
    )


class Event:
    def __iadd__(self, callback):
        self.callback = callback
        return self


@pytest.mark.parametrize("host", [False, True])
def test_missing_ui_stops_before_creating_window_or_browser(tmp_path, monkeypatch, host):
    monkeypatch.setattr(base, "dist_index", str(tmp_path / "missing" / "index.html"))
    create_window = Mock()
    browser = Mock()
    monkeypatch.setattr(ui_app.webview, "create_window", create_window)
    monkeypatch.setattr(ui_app, "_open_in_browser", browser)

    with pytest.raises(FileNotFoundError, match="Web UI build file not found"):
        ui_app.launch(host=host)

    create_window.assert_not_called()
    browser.assert_not_called()


def test_normal_webview_launch(launch_setup):
    ui_app.launch()

    assert launch_setup.create_window.call_args.kwargs["url"] == launch_setup.index.as_uri()
    launch_setup.api.set_window.assert_called_once_with(launch_setup.window)
    launch_setup.start.assert_called_once()
    launch_setup.api.close.assert_called_once()
    launch_setup.browser.assert_not_called()


def test_missing_webview2_falls_back_before_creating_window(launch_setup, monkeypatch):
    monkeypatch.setattr(base, "is_win", True)
    monkeypatch.setattr(ui_app, "is_webview2_installed", lambda: False)

    ui_app.launch()

    launch_setup.create_window.assert_not_called()
    launch_setup.start.assert_not_called()
    launch_setup.browser.assert_called_once()


@pytest.mark.parametrize("stage", ["create", "start"])
def test_webview_failure_uses_browser_and_closes_api(launch_setup, stage):
    failing_call = launch_setup.create_window if stage == "create" else launch_setup.start
    failing_call.side_effect = RuntimeError("renderer failed")

    ui_app.launch()

    launch_setup.api.close.assert_called_once()
    launch_setup.browser.assert_called_once()


def test_failed_webview_and_browser_preserve_both_reasons(launch_setup):
    launch_setup.start.side_effect = RuntimeError("renderer failed")
    launch_setup.browser.side_effect = RuntimeError("no browser")

    with pytest.raises(RuntimeError, match="renderer failed.*no browser"):
        ui_app.launch()

    launch_setup.api.close.assert_called_once()


def test_async_webview2_failure_falls_back_and_restores_callback(launch_setup, monkeypatch):
    monkeypatch.setattr(base, "is_win", True)
    monkeypatch.setattr(ui_app, "is_webview2_installed", lambda: True)

    class FakeEdgeChrome:
        def on_webview_ready(self, sender, args):
            pass

    original = FakeEdgeChrome.on_webview_ready
    module = ModuleType("webview.platforms.edgechromium")
    module.EdgeChrome = FakeEdgeChrome
    monkeypatch.setitem(sys.modules, module.__name__, module)
    edge = FakeEdgeChrome()
    edge.form = Mock()

    def fail_async(**kwargs):
        edge.on_webview_ready(None, SimpleNamespace(IsSuccess=False, InitializationException="runtime failure"))

    launch_setup.start.side_effect = fail_async
    ui_app.launch()

    edge.form.Close.assert_called_once()
    launch_setup.browser.assert_called_once()
    launch_setup.api.close.assert_called_once()
    assert FakeEdgeChrome.on_webview_ready is original


def browser_setup(monkeypatch):
    api = Mock()
    server = SimpleNamespace(server_port=12345)
    stop = Mock()
    event = Mock()
    event.is_set.return_value = False
    monkeypatch.setattr(ui_app, "Api", lambda: api)
    monkeypatch.setattr(ui_app, "_start_local_server", lambda directory, api: server)
    monkeypatch.setattr(ui_app, "_stop_local_server", stop)
    monkeypatch.setattr(ui_app.threading, "Event", lambda: event)
    return SimpleNamespace(api=api, server=server, stop=stop, event=event)


def test_no_browser_is_an_error_and_cleans_up(monkeypatch):
    setup = browser_setup(monkeypatch)
    monkeypatch.setattr(ui_app, "_launch_app_window", lambda url: None)
    monkeypatch.setattr(webbrowser, "open", lambda url: False)

    with pytest.raises(RuntimeError, match="No browser could be opened"):
        ui_app._open_in_browser()

    setup.stop.assert_called_once_with(setup.server)
    setup.api.close.assert_called_once()


def test_default_browser_exception_still_cleans_up(monkeypatch):
    setup = browser_setup(monkeypatch)
    monkeypatch.setattr(ui_app, "_launch_app_window", lambda url: None)
    monkeypatch.setattr(webbrowser, "open", Mock(side_effect=OSError("cannot launch browser")))

    with pytest.raises(OSError, match="cannot launch browser"):
        ui_app._open_in_browser()

    setup.stop.assert_called_once_with(setup.server)
    setup.api.close.assert_called_once()


def test_failed_app_browser_tries_default_browser(tmp_path, monkeypatch):
    setup = browser_setup(monkeypatch)
    process = Mock()
    process.poll.return_value = 1
    profile = tmp_path / "browser-profile"
    profile.mkdir()
    open_default = Mock(return_value=True)
    monkeypatch.setattr(ui_app, "_launch_app_window", lambda url: (process, str(profile)))
    monkeypatch.setattr(webbrowser, "open", open_default)

    ui_app._open_in_browser()

    open_default.assert_called_once_with("http://127.0.0.1:12345/index.html")
    setup.event.wait.assert_called_once_with()
    setup.stop.assert_called_once_with(setup.server)
    setup.api.close.assert_called_once()
    assert not profile.exists()


def test_normal_app_browser_exit_does_not_reopen_browser(tmp_path, monkeypatch):
    setup = browser_setup(monkeypatch)
    process = Mock()
    process.poll.return_value = 0
    profile = tmp_path / "browser-profile"
    profile.mkdir()
    open_default = Mock(return_value=True)
    monkeypatch.setattr(ui_app, "_launch_app_window", lambda url: (process, str(profile)))
    monkeypatch.setattr(webbrowser, "open", open_default)

    ui_app._open_in_browser()

    open_default.assert_not_called()
    setup.stop.assert_called_once_with(setup.server)
    setup.api.close.assert_called_once()
    assert not profile.exists()


def test_browser_server_failure_still_closes_api(monkeypatch):
    api = Mock()
    monkeypatch.setattr(ui_app, "Api", lambda: api)
    monkeypatch.setattr(ui_app, "_start_local_server", Mock(side_effect=OSError("cannot bind")))

    with pytest.raises(OSError, match="cannot bind"):
        ui_app._open_in_browser()

    api.close.assert_called_once()
