"""Report fatal errors even when a frozen Windows build has no console."""

import os
import sys
import tempfile
import time
import traceback


_CLI_COMMANDS = {"patch", "prelaunch", "config", "mods", "uninstall"}
_diagnostics_handler = None


def set_diagnostics_handler(handler) -> None:
    """Register the normal crash reporter once the app has finished importing."""
    global _diagnostics_handler
    _diagnostics_handler = handler


def _is_gui_invocation() -> bool:
    args = sys.argv[1:]
    return not any(arg in _CLI_COMMANDS or arg in {"--help", "-h", "--version", "-v"} for arg in args)


def _write_error_log(details: str) -> str | None:
    exe_dir = os.path.dirname(os.path.abspath(sys.executable))
    candidates = [os.path.join(exe_dir, "logs", "startup.log")]
    try:
        candidates.append(os.path.join(tempfile.gettempdir(), "Dota2-Minify", "startup.log"))
    except OSError:
        pass

    for path in candidates:
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "a", encoding="utf-8", errors="backslashreplace") as log_file:
                log_file.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}]\n{details}\n")
            return path
        except OSError:
            continue
    return None


def _show_windows_error(message: str) -> None:
    import ctypes

    # A native dialog also works if tkinter, pywebview, or their imports failed.
    ctypes.windll.user32.MessageBoxW(None, message, "Dota2-Minify", 0x10 | 0x40000)


def _handle_unhandled_exception(exc_type, exc_value, exc_traceback) -> None:
    details = "".join(traceback.format_exception(exc_type, exc_value, exc_traceback))
    log_path = _write_error_log(details)

    if sys.platform == "win32" and _is_gui_invocation():
        location = f"Details were saved to:\n{log_path}" if log_path else "Could not write a startup log."
        message = f"Minify could not start.\n\n{exc_type.__name__}: {exc_value}\n\n{location}"
        try:
            _show_windows_error(message)
        except Exception:
            pass

    # PyInstaller's windowed builds have no original stderr; retain the traceback
    # when a console is available (e.g. a Linux build or a developer's terminal).
    if sys.__stderr__ is not None:
        try:
            traceback.print_exception(exc_type, exc_value, exc_traceback, file=sys.__stderr__)
        except Exception:
            pass

    # The native message should appear before optional ZIP creation, which may
    # take time if the user's existing logs are large.
    if _diagnostics_handler is not None:
        try:
            _diagnostics_handler(exc_type, exc_value, exc_traceback)
        except Exception:
            # Reporting must still work if the normal logging system is broken.
            pass


def install_exception_handler() -> None:
    if getattr(sys, "frozen", False):
        sys.excepthook = _handle_unhandled_exception
        # Windows windowed executables start with no stdout/stderr. Some
        # dependencies access the streams before pywebview replaces them.
        for name in ("stdout", "stderr"):
            if getattr(sys, name, None) is None:
                try:
                    setattr(sys, name, open(os.devnull, "w", encoding="utf-8"))
                except OSError:
                    pass


def report_exception_and_exit() -> None:
    _handle_unhandled_exception(*sys.exc_info())
    raise SystemExit(1) from None


def run_app(app) -> None:
    try:
        app()
    except Exception:
        if not getattr(sys, "frozen", False):
            raise
        # Typer installs its own excepthook when invoked, so report errors
        # directly rather than relying on the hook remaining unchanged.
        report_exception_and_exit()
