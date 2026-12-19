# Validation for 0.1.1

Locally exercised on macOS Sonoma 14.0 (Apple silicon), Calibre 7.6:

- Go unit tests with the race detector; Go vet.
- Python tests for configuration, executable integrity, launchd arguments,
  stop/uninstall semantics, stale status, URL allowlists and SQLite WAL snapshots.
- Installable universal ZIP: both architectures present, matching SHA-256
  manifest entries, ad-hoc signatures validated and dependency notices included.
- Calibre's real plugin loader in a separate configuration profile, Qt dialog
  rendering, link controls, bundled companion extraction and QR generation.
- Actual LaunchAgent start and stop, session-only startup, loopback OPDS request,
  tsnet sign-in readiness and listener cleanup after stopping.
- Companion running alongside an existing Calibre server, with the original
  metadata database hash unchanged after catalogue creation.
- Human-authorized test node: library and OPDS requests through a separate
  Tailscale client returned HTTP 200; a write request returned HTTP 405.
- Normal host internet connectivity remained available during that test.

CI tests the Go/Python code on Linux and builds both macOS architectures on a
macOS runner. It installs current Calibre and runs plugin and service smoke
tests. Test results are visible in the repository's Actions tab.

Not locally exercised: Intel execution, sleep/wake and logout/login over long
periods, very large catalogues, managed-Mac application policies, or every
third-party OPDS reader. The Intel binary is cross-compiled; this first release
is a prerelease and is not Developer ID notarized.

The shutdown sequence was also exercised repeatedly after CI exposed a race
between child-process cleanup and Tailscale teardown.
