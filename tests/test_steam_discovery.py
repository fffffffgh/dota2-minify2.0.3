import os
import sys
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock

import pytest
from core import steam


@pytest.fixture
def discovery(monkeypatch):
    state = {"steam_library": ""}
    monkeypatch.setattr(steam.config, "get", lambda key, default=None: state.get(key, default))
    monkeypatch.setattr(steam.config, "set", lambda key, value: state.__setitem__(key, value))

    def find_library(root):
        state["steam_library"] = root
        return True

    monkeypatch.setattr(steam, "find_library_from_vdf", find_library)
    return state


def install_fake_tk(monkeypatch):
    root = Mock()
    tk = ModuleType("tkinter")
    tk.Tk = Mock(return_value=root)
    tk.filedialog = SimpleNamespace(askdirectory=Mock())
    tk.messagebox = SimpleNamespace(askokcancel=Mock(return_value=True), showerror=Mock())
    monkeypatch.setitem(sys.modules, "tkinter", tk)
    return tk, root


def test_configured_library_needs_no_dialog(discovery, monkeypatch):
    discovery["steam_library"] = "/fake/steam"
    tk, _ = install_fake_tk(monkeypatch)

    assert steam.handle_non_default_path("/fake/steam") == "/fake/steam"
    tk.Tk.assert_not_called()


def test_manual_steam_selection_updates_config_and_closes_dialog(discovery, tmp_path, monkeypatch):
    tk, root = install_fake_tk(monkeypatch)
    selected = str(tmp_path / "Steam")
    tk.filedialog.askdirectory.return_value = selected

    assert steam.handle_non_default_path("") == os.path.normpath(selected)
    assert discovery["steam_root"] == os.path.normpath(selected)
    assert discovery["steam_library"] == os.path.normpath(selected)
    tk.messagebox.askokcancel.assert_called_once()
    root.destroy.assert_called_once()


def test_user_cancelling_steam_selection_closes_dialog(discovery, monkeypatch):
    tk, root = install_fake_tk(monkeypatch)
    tk.messagebox.askokcancel.return_value = False

    with pytest.raises(SystemExit) as error:
        steam.handle_non_default_path("")

    assert error.value.code is None
    tk.filedialog.askdirectory.assert_not_called()
    root.destroy.assert_called_once()


def test_missing_tk_reports_original_error_and_manual_config_guidance(discovery, monkeypatch):
    monkeypatch.setitem(sys.modules, "tkinter", None)

    with pytest.raises(RuntimeError, match="steam_root.*steam_library") as error:
        steam.handle_non_default_path("")

    assert isinstance(error.value.__cause__, ModuleNotFoundError)
    assert "tkinter" in str(error.value)


def test_unavailable_display_reports_original_error(discovery, monkeypatch):
    tk, root = install_fake_tk(monkeypatch)
    tk.Tk.side_effect = OSError("no display available")

    with pytest.raises(RuntimeError, match="no display available") as error:
        steam.handle_non_default_path("")

    assert isinstance(error.value.__cause__, OSError)
    root.destroy.assert_not_called()
    tk.messagebox.showerror.assert_not_called()


def test_failed_folder_picker_closes_dialog_and_preserves_error(discovery, monkeypatch):
    tk, root = install_fake_tk(monkeypatch)
    tk.filedialog.askdirectory.side_effect = OSError("folder picker failed")

    with pytest.raises(RuntimeError, match="folder picker failed") as error:
        steam.handle_non_default_path("")

    assert isinstance(error.value.__cause__, OSError)
    root.destroy.assert_called_once()
    tk.messagebox.showerror.assert_not_called()
