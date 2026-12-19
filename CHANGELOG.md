# Changelog

## 0.1.1 — prerelease

- Stop the Calibre worker before potentially slow Tailscale teardown, including
  stop requests during network startup.
- Bound the LaunchAgent shutdown grace period.
- Repeat lifecycle checks after a CI shutdown race was found.

## 0.1.0 — withdrawn prerelease

The initial download was returned to draft after a subsequent CI run found a
worker shutdown race. Use 0.1.1 or later.


- macOS Calibre toolbar plugin with selected-library setup and startup controls.
- Independent tsnet companion without a system VPN interface.
- Read-only web and OPDS access from a private, consistent catalogue snapshot.
- Sign-in, sign-out, readable links, phone QR codes, and credential-free diagnostics.
- Background LaunchAgent with explicit stop and removal controls.
- Apple silicon and Intel companion binaries bundled in one plugin ZIP.
- Automated tests, Calibre UI smoke tests, dependency notices, and release workflow.

Known limits: macOS only; manual catalogue refresh; no remote editing or
server-side annotation sync; ad-hoc signed, not notarized; shared tailnets
require deliberate access policy configuration.
