"""Plugin loader"""

import sublime_plugin

PACKAGE_NAME = __name__.split(".")[0]

# load implementation
sublime_plugin.reload_plugin(f"{PACKAGE_NAME}.language.pyserver_client.main")
sublime_plugin.reload_plugin(f"{PACKAGE_NAME}.environment.commands")
