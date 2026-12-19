# Security and privacy

Remote access is limited by your Tailscale network policy. Any peer allowed
by that policy to reach this node and port can browse and download the
selected library. There is no additional Calibre password in this first
version. Use a personal tailnet or restrict access with Tailscale grants.

The Calibre web worker binds only to 127.0.0.1, with local unauthenticated writes
explicitly disabled. The remote proxy allows reading methods only and does
not forward Calibre write endpoints. Other programs running as your macOS
user can access your local server and private state directory.

HTTP is carried inside Tailscale's encrypted device-to-device connection.
The browser may label the HTTP URL as insecure because it does not see an
HTTPS certificate. No public listener or router port-forward is created.

Tailscale operates the coordination service and may receive its standard
client diagnostic logs. This project adds no analytics. Authentication URLs
and node credentials are local private state: do not attach your app-data
folder to bug reports. Diagnostic exports must exclude them.

Report security problems privately through the repository's GitHub security
advisories rather than publishing credentials or book data in an issue.

The worker reads a private SQLite snapshot, allowing coexistence with the desktop
application without disabling Calibre's single-writer instance guard. Original
book files are read in place. Catalogue updates require an explicit refresh.
