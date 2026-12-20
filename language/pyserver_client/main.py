"""Plugin entry point for PythonTools"""

import logging
import os
import shlex
from collections import defaultdict
from pathlib import Path
from shutil import which as sh_which
from typing import Any, List, Optional

import sublime

from ..plugin_core.child_process import Module, ProcessOptions
from ..plugin_core.language_client import (
    LanguageClient,
    PluginCoreApplyTextChangesCommand,
    PluginCoreEventListener,
    PluginCoreTextChangeListener,
)
from ..plugin_core.language_client import (
    PluginCoreTextCommand as _PluginCoreTextCommand,
)
from ..plugin_core.language_client import (
    register_language_client,
    unregister_language_client,
)
from ..plugin_core.options import ClientOptions, ServerOptions, TransportKind
from ..plugin_core.utils import debounce

# -------------------------- Globals ------------------------------------
PACKAGE_NAME = __name__.split(".")[0]
COMMAND_NAME = "python_tools"
SCOPE_SELECTOR = "source.python"

LOGGER = logging.getLogger(PACKAGE_NAME)
CLIENT: Optional[LanguageClient] = None

# -------------------------- Settings -----------------------------------
SETTINGS_BASENAME = "Python.sublime-settings"
# Setting keys
SETTINGS_EXECUTABLE = "python"
SETTINGS_ENVS = "envs"
SETTINGS_ARGS = "args"
SETTINGS_LOG_LEVEL = "logging_level"


def get_setting(field: str, default: Optional[Any] = None) -> Optional[Any]:
    return sublime.load_settings(SETTINGS_BASENAME).get(field, default)


# -------------------------- Commands -----------------------------------


class PythonToolsCommand(_PluginCoreTextCommand):
    """'COMMAND_NAME' implementation"""


# -------------------------- Helpers ------------------------------------


@debounce(5)
def _run_set_environment_command():
    sublime.active_window().run_command(f"{COMMAND_NAME}_set_environment")


def get_envs() -> Optional[dict]:
    """Retrieve environments defined in '*.sublime-settings' or trigger setup."""
    if envs := get_setting(SETTINGS_ENVS):
        return envs

    _run_set_environment_command()
    return None


_SETTINGS_TO_LEVEL = defaultdict(
    lambda: logging.NOTSET,
    {
        "error": logging.ERROR,
        "warning": logging.WARNING,
        "info": logging.INFO,
        "debug": logging.DEBUG,
    },
)


def _get_logging_level() -> int:
    """Return logging level from settings."""
    level = get_setting(SETTINGS_LOG_LEVEL, "").lower()
    return _SETTINGS_TO_LEVEL[level]


def setup_logger() -> None:
    """Configure logger."""

    LOGGER.setLevel(_get_logging_level())
    handler = logging.StreamHandler()
    handler.setFormatter(
        logging.Formatter("%(levelname)s %(filename)s:%(lineno)d  %(message)s")
    )
    LOGGER.addHandler(handler)


def get_python() -> str:
    """Get python executable"""

    python = get_setting(SETTINGS_EXECUTABLE)
    executable = sh_which(python, mode=os.X_OK) or sh_which("python", mode=os.X_OK)
    if executable:
        return executable
    return ""


def server_argv() -> List[str]:
    """Collect server arguments from settings and logger level."""

    settings = sublime.load_settings(SETTINGS_BASENAME)
    args = set(shlex.split(settings.get("args", "")))

    if LOGGER.level == logging.DEBUG:
        args.add("--verbose")
    return list(filter(None, args))


def server_cwd() -> Optional[Path]:
    """Return working directory for server."""
    return Path(sublime.packages_path()) / PACKAGE_NAME / "pyserver"


def get_process_options() -> ProcessOptions:
    """Get process options"""

    return Module(
        get_python(),
        "pyserver",
        server_argv(),
        str(server_cwd()),
        get_envs(),
    )


# -------------------------- Entry Points ------------------------------------


def get_client_options():
    """"""
    options = ClientOptions(SETTINGS_BASENAME, COMMAND_NAME)
    return options


def get_server_options():
    """"""
    options = ServerOptions(TransportKind.Ipc)
    options.get_process_options = get_process_options
    return options


def plugin_loaded() -> None:
    """Executed when plugin is loaded."""
    setup_logger()

    global CLIENT
    CLIENT = LanguageClient(
        "PyserverClient",
        get_server_options(),
        get_client_options(),
    )
    register_language_client(SCOPE_SELECTOR, CLIENT)


def plugin_unloaded() -> None:
    """Executed before plugin is unloaded."""
    if CLIENT:
        CLIENT.shutdown()
        unregister_language_client(SCOPE_SELECTOR)


__all__ = [
    "PluginCoreEventListener",
    "PluginCoreTextChangeListener",
    "PluginCoreApplyTextChangesCommand",
    "PythonToolsCommand",
]
