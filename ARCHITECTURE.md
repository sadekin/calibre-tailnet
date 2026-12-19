# Architecture

The Calibre InterfaceAction plugin supplies setup, sign-in, status, links, and
start/stop/uninstall controls. A macOS LaunchAgent runs an independent Go
companion using tsnet. That companion starts a loopback-only, read-only
calibre-server process and proxies HTTP from a listener inside its tailnet.

The plugin and companion use a user-private app-data directory. Status is
published atomically as JSON; local commands use a Unix socket restricted to
the current user. No management API is exposed to the tailnet. The plugin
uses argument arrays, not shell command interpolation.

The background service loads one selected library. Switching libraries in
Calibre does not silently change what is shared. Updating the selected
library requires an explicit Save and Start action. Stopping unloads the
LaunchAgent; uninstalling removes its registration and executable while
retaining account state until the user explicitly removes it.
