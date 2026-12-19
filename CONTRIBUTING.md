# Contributing

Use a recent Go toolchain (the version is pinned in companion/go.mod), Python
3.11+, and macOS with Calibre 7+ for UI/lifecycle testing.

```sh
python3 -m unittest discover -s tests -v
go -C companion test -race ./...
go -C companion vet ./...
```

Build each companion architecture, then bundle the installable plugin:

```sh
mkdir -p build
CGO_ENABLED=0 GOOS=darwin GOARCH=arm64 go -C companion build -trimpath -ldflags='-s -w -X main.version=0.1.0' -o ../build/calibre-tailnet-darwin-arm64 ./cmd/calibre-tailnet
CGO_ENABLED=0 GOOS=darwin GOARCH=amd64 go -C companion build -trimpath -ldflags='-s -w -X main.version=0.1.0' -o ../build/calibre-tailnet-darwin-amd64 ./cmd/calibre-tailnet
codesign --force --sign - build/calibre-tailnet-darwin-arm64
codesign --force --sign - build/calibre-tailnet-darwin-amd64
python3 scripts/notices.py
python3 scripts/package.py
```

For a native-only development ZIP, pass `--architectures arm64` (or `amd64`)
to package.py. Never publish a native-only ZIP as the universal release.

Test using a separate `CALIBRE_CONFIG_DIRECTORY`, not your everyday profile.
`scripts/calibre_smoke.py` exercises the real plugin loader and dialog without
starting or authorizing a Tailscale node. `scripts/lifecycle_smoke.py` tests actual
LaunchAgent start/stop, a loopback OPDS request and tsnet sign-in readiness
without authorizing an account. `TAILNET_TEST_LIBRARY` identifies a
test library; `TAILNET_SCREENSHOT` optionally captures the dialog.

Do not commit node state, auth URLs, local app data, real book files or local
library paths. Submit focused changes and include the checks you ran.

Release: update all version constants and the CI asset names, create a `vX.Y.Z`
tag, and push it. The release workflow builds a macOS ZIP with both CPU
architectures and dependency notices. Initial releases are marked prerelease.
