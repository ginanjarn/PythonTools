"""Plugin entry point for PythonTools"""

import logging
import os
import shlex
import time
from dataclasses import asdict
from pathlib import Path
from shutil import which as sh_which
from typing import List, Optional

import sublime
import sublime_plugin

from ..constant import LOGGING_CHANNEL, COMMAND_PREFIX, PACKAGE_NAME, SETTINGS_BASENAME
from ..plugin_core.child_process import ChildProcess, ProcessArgs
from ..plugin_core.client import Client
from ..plugin_core.transport_stdio import StandardIO

from ..plugin_core.plugin import (
    BasePlugin,
    is_valid_document,
    _BaseTextCommand,
    EventListener,
    TextChangeListener,
)

# -------------------------- Globals ------------------------------------

LOGGER = logging.getLogger(LOGGING_CHANNEL)
CLIENT: Optional[Client] = None
_RUN_COMMAND_AFTER: float = -1

# -------------------------- Helpers ------------------------------------


def _run_set_environment_command():
    global _RUN_COMMAND_AFTER
    now = time.time()
    if now < _RUN_COMMAND_AFTER:
        return None

    _RUN_COMMAND_AFTER = now + 5  # prevent repeated calls within 5s
    sublime.active_window().run_command(f"{COMMAND_PREFIX}_set_environment")
    return None


def get_envs() -> Optional[dict]:
    """Retrieve environments defined in '*.sublime-settings' or trigger setup."""
    settings = sublime.load_settings(SETTINGS_BASENAME)
    if envs := settings.get("envs"):
        return envs

    _run_set_environment_command()
    return None


_name_to_level_map = {
    "error": logging.ERROR,
    "warning": logging.WARNING,
    "info": logging.INFO,
    "debug": logging.DEBUG,
}


def _get_logging_level() -> int:
    """Return logging level from settings."""

    settings = sublime.load_settings(SETTINGS_BASENAME)
    level = settings.get("logging_level")
    try:
        return _name_to_level_map[level.lower()]
    except KeyError:
        return logging.NOTSET


def setup_logger() -> None:
    """Configure logger."""
    LOGGER.setLevel(_get_logging_level())
    handler = logging.StreamHandler()
    handler.setFormatter(
        logging.Formatter("%(levelname)s %(filename)s:%(lineno)d  %(message)s")
    )
    LOGGER.addHandler(handler)


def server_executable() -> List[str]:
    """Get server executable."""
    settings = sublime.load_settings(SETTINGS_BASENAME)
    executable = settings.get("python")
    if not executable:
        executable = sh_which("python", mode=os.X_OK)
    if not executable:
        raise RuntimeError("Unable to find Python executable")
    return [executable, "-m", "pyserver", "-i"]


def server_args() -> List[str]:
    """Collect server arguments from settings and logger level."""
    settings = sublime.load_settings(SETTINGS_BASENAME)
    args = set(shlex.split(settings.get("args", "")))

    if LOGGER.level == logging.DEBUG:
        args.add("--verbose")
    return list(filter(None, args))


def server_command() -> List[str]:
    """Build server command with executable and args."""
    return server_executable() + server_args()


def server_cwd() -> Optional[Path]:
    """Return working directory for server."""
    return Path(sublime.packages_path()) / PACKAGE_NAME / "pyserver"


# -------------------------- Event Listener ------------------------------------


class ServerRunner(BasePlugin, sublime_plugin.EventListener):
    def on_activated_async(self, view: sublime.View):
        if not (
            is_valid_document(view)
            and self.client
            and not self.client.is_ready()
        ):
            return
        args = ProcessArgs(server_command(), env=get_envs())
        view.run_command(
            COMMAND_PREFIX, {"action": "start_server", "process_args": asdict(args)}
        )


# -------------------------- Plugin Commands ------------------------------------


class PythonToolsCommand(_BaseTextCommand):
    """"""


# -------------------------- Client Setup ------------------------------------


def setup_client() -> None:
    """Initialize client singleton."""
    global CLIENT
    child = ChildProcess(ProcessArgs(server_command(), server_cwd()))
    CLIENT = Client(child, StandardIO(child))


def setup_plugins() -> None:
    """Attach client to all commands and event listeners."""
    BasePlugin.client = CLIENT


# -------------------------- Entry Points ------------------------------------


def plugin_loaded() -> None:
    """Executed when plugin is loaded."""
    setup_logger()
    setup_client()
    setup_plugins()


def plugin_unloaded() -> None:
    """Executed before plugin is unloaded."""
    if CLIENT:
        CLIENT.shutdown()


__all__ = [
    "ServerRunner",
    "PythonToolsCommand",
    "EventListener",
    "TextChangeListener",
]
