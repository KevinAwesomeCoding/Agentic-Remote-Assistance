# Integration boundary

This repository has its own Windows host application, macOS app target, and assistance relay. The original Game Installer keeps its existing integration and source copy so its releases remain independent. Changes in this repository do not automatically update the installer.

## Build and deployment

- `clients/windows/` builds a per-user Windows installer on Windows x64.
- `clients/macos/` builds an ad-hoc signed app bundle and DMG on macOS 14 or newer.
- `.github/workflows/ci.yml` validates the protocol tests and both platform packages on GitHub-hosted runners.
- `.github/workflows/release.yml` builds both installers and attaches them to a prerelease when a `v*` tag is pushed.
- The Cloudflare Worker and identity provider must be configured separately. No account state, OAuth secrets, or deployed relay URL is bundled into the apps.

The first public preview is not notarized or code-signed with a Developer ID for macOS and is unsigned on Windows. The protocol tests do not replace a two-computer session test. Configure the relay and test pairing, permissions, pause, command, input, and disconnect behavior before relying on a release.
