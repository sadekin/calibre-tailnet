# Calibre Tailnet

**Your Calibre library, privately available on your phone.**

A Calibre toolbar plugin and a small background companion connect one selected
library to your Tailscale network. Browse books in a browser or add the OPDS
catalogue to a compatible reader. No router port-forwarding or macOS system VPN
extension is needed on the library host.

**v0.1.0 is a prerelease for macOS 13+ on Apple silicon and Intel, with Calibre
7+.** Tested locally with Calibre 7.6; CI also smoke-tests the current Calibre
release. Windows and Linux desktop integration are not included yet.

## Install

1. Install [Calibre](https://calibre-ebook.com/download) on your Mac and
   [Tailscale](https://tailscale.com/download) on your phone. The Mac does not
   need the Tailscale menu-bar app for this plugin.
2. Download **Calibre-Tailnet-0.1.0.zip** from
   [Releases](https://github.com/sadekin/calibre-tailnet/releases).
3. In Calibre, open **Preferences → Plugins → Load plugin from file**, select
   the ZIP, accept Calibre's plugin-installation notice, and restart Calibre.
4. Add **Calibre Tailnet** to your toolbar through **Preferences → Toolbars &
   menus** if it is not already visible. Open it.
5. Check the selected library, device name, and startup preference. Choose
   **Save / refresh and start**. This installs the bundled companion into your
   user account and starts its LaunchAgent; administrator privileges are not
   required.
6. Once the status asks you to sign in, click **Sign in**. Use the same
   Tailscale account as your phone; approve the device in the admin console if
   your network requires it.
7. Connect Tailscale on your phone. Use **Copy link**, **Show QR code**, or
   **Copy OPDS link** to open your library.

Keep the Mac awake, online, and logged in. Sharing continues when the Calibre
window closes. Closing the plugin dialog does not stop sharing.

## What is private, and who can read?

The library is available only inside your tailnet. **Any peer allowed by your
Tailscale network policy to reach this node and port can read and download
books.** There is no separate Calibre password in this version. Use a personal
tailnet or configure restrictive Tailscale grants.

The companion uses Tailscale's [tsnet](https://tailscale.com/docs/features/tsnet)
library, with its own node identity and userspace networking. It does not
configure your Mac's DNS, system routes, exit nodes, public Funnel endpoints,
or router. The phone still needs the Tailscale client. Standard Tailscale
service policies, account limits and diagnostic logging apply.

The URL uses HTTP inside the encrypted Tailscale connection. An HTTP browser
warning does not describe the encryption of that underlying connection.

## Catalogue refresh and read-only access

The web worker uses Calibre's installed APIs and a consistent SQLite backup
of the selected catalogue. Book files are read from your existing library;
they are not uploaded or duplicated. This allows the desktop application to
keep its normal single-writer instance protection.

**After adding, removing, renaming or editing books, choose Save / refresh and
start to refresh the shared catalogue.** Existing links can temporarily fail
if a book was moved before refresh. Automatic refresh and editing/uploading
through the web interface are not supported. Server-side annotation and
reading-position synchronization are not supported; browser-local reading
features may still work.

## Stop, sign out, or remove

- **Stop sharing:** stops the companion and disables its registration at the
  next login. Your startup preference is remembered for the next manual start.
- **Sign out:** disconnects this companion node from your account. It does not
  affect another Tailscale client on your Mac or phone.
- **Remove background service:** stops sharing and removes the LaunchAgent and
  installed companion executable. Your library and saved node state remain.
- **Remove the Calibre plugin:** first remove the background service using its
  button; then remove the plugin through Calibre Preferences. Removing the
  plugin ZIP alone does not stop an independent background service.

For complete cleanup after removing the service, delete
`~/Library/Application Support/CalibreTailnet` and remove the companion device
from your Tailscale admin console. That folder contains credentials; do not
share it in an issue.

## Troubleshooting

- **Sign in never appears:** check your internet connection; wait for the
  startup status to finish, then use Sign in again.
- **Device needs approval:** approve it in your Tailscale admin console.
- **Library does not load:** connect Tailscale on the reader, verify it is in
  the same tailnet, and check the network grants. Include `http://` and the
  port in the address. Try the numeric address from the private status file if
  your reader cannot resolve MagicDNS.
- **Local port busy:** choose another local server port and start again. The
  companion never adopts an unknown process already occupying that port.
- **Calibre updated or moved:** reopen the plugin from the updated Calibre app
  and start again so its executable path is refreshed.
- **Service error:** local details are in `calibre.log` and `service-error.log`
  inside the app-data directory. Inspect and redact before sharing logs.
- **macOS refuses the helper:** release executables have ad-hoc signatures,
  not Developer ID notarization. Managed or restricted Macs may reject them;
  build from source or wait for a notarized distribution. No protection is
  disabled by the plugin.

The diagnostic summary button excludes authentication URLs, credentials,
private library paths and book metadata. Read [SECURITY.md](SECURITY.md) before
using a shared tailnet.

## Build and contribute

See [CONTRIBUTING.md](CONTRIBUTING.md) for reproducible build commands, isolated
Calibre smoke tests, and release instructions. See
[ARCHITECTURE.md](ARCHITECTURE.md) for the process boundaries.

This is an independent community project, not an official Calibre or Tailscale
product. Project code is MIT licensed. The companion links third-party
libraries under their respective licenses; release ZIPs include their notices.
