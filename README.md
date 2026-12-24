# Agentic Remote Assistance

A focused home for the agentic remote-assistance system: its authenticated relay, device-side adapters, and agent-facing MCP tools. This project is separate from the Game Installer repository; the original installer remains unchanged.

## What is here

- `remote_support/cloudflare/` — Cloudflare Worker and Durable Object relay that exposes authenticated MCP tools.
- `remote_support/` — Python relay client, local development relay, Windows assistance adapter, and pinned WinReach bridge.
- `clients/macos/` — standalone SwiftUI host app, relay client, consent/session controller, and app-scoped Accessibility adapter.
- `tests/test_remote_support_relay.py` — local relay protocol tests.

This repository also builds standalone Windows and macOS host apps. See [Windows build notes](clients/windows/README.md), [macOS build notes](clients/macos/README.md), and [INTEGRATION.md](INTEGRATION.md) for release and deployment limits.

## Safety model

Starting remote assistance grants the authenticated supporter screen access, diagnostics, shell commands, and input for that session. After the supporter accepts the waiting-room request, the host pairs automatically and does not prompt for each action. The owner can pause or disconnect. Operating-system permissions and the app user's privileges still apply.

Both host apps provide **Check connection** before starting a session. It checks the relay's public metadata without creating a session or sending a credential, reports common network failures, and lets the owner copy the result for troubleshooting. A reachable relay does not prove supporter authentication, pairing, or remote control works.

Diagnostics-only and assistance scopes are separate: `remote-assistance:diagnostics` and `remote-assistance:control`. Keep OAuth secrets and local Cloudflare state out of git.

## Releases

Push a `v*` tag to build a Windows per-user installer and a macOS DMG, then attach both to a GitHub prerelease. The first release is marked as a preview; code signing and notarization are not configured yet.

## Development

Requirements: Python 3.9+ for the Python components, Node.js 24+ for the pinned WinReach runtime, and Wrangler for Cloudflare development/deployment. The macOS app builds on macOS 14 or newer; the Windows installer builds on Windows x64 with Python 3.11, Node.js 24, and Inno Setup 6.

```sh
python -m unittest discover -s tests
node --test remote_support/cloudflare/test/worker.test.mjs
npm ci --prefix remote_support/winreach --omit=dev --ignore-scripts --no-audit --no-fund
```

For local relay development, see `remote_support/relay.py`. For Worker configuration and identity-provider setup, see [remote_support/cloudflare/README.md](remote_support/cloudflare/README.md). Never deploy until the OAuth issuer, audience, allowed supporter identity, Worker binding, and scopes have been configured and reviewed.
