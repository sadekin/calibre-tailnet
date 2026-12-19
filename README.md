# Calibre Tailnet

Private remote access to your Calibre library, with a Calibre toolbar plugin
and a small background companion powered by Tailscale's `tsnet` library.

**Initial platform: macOS 13+ (Apple silicon and Intel), Calibre 7+.**
The reader needs Tailscale on their phone or other reading device.

The companion runs a read-only Calibre content server on loopback and exposes
it only on your tailnet. It does not install a system VPN interface, change
system DNS, configure an exit node, or publish a public Funnel endpoint.
It can keep serving after the Calibre window closes, while your Mac is awake
and your account is logged in.

See [architecture](ARCHITECTURE.md) and [security](SECURITY.md).

## Development status

Under active development. Installation and release instructions will be added
with the tested implementation. This is an independent community project,
not an official Calibre or Tailscale product.

## License

Project code: MIT. The companion links third-party dependencies, including
Tailscale (BSD-3-Clause); their licenses remain applicable.
