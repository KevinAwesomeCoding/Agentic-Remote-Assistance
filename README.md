# Agentic Remote Assistance

A focused home for the agentic remote-assistance system: its authenticated relay, device-side adapters, and agent-facing MCP tools. This project is separate from the Game Installer repository; the original installer remains unchanged.

## What is here

- `remote_support/cloudflare/` — Cloudflare Worker and Durable Object relay that exposes authenticated MCP tools.
- `remote_support/` — Python relay client, local development relay, Windows assistance adapter, and pinned WinReach bridge.
- `clients/macos/` — macOS relay client, consent/session controller, and app-scoped Accessibility adapter extracted from the Game Installer macOS client.
- `tests/test_remote_support_relay.py` — local relay protocol tests.

The current Windows session UI and some application packaging hooks still live in the Game Installer codebase. This repository isolates the assistance-specific service and adapter source; it is not yet a standalone signed desktop installer. See [INTEGRATION.md](INTEGRATION.md) for the boundary and follow-up work.

## Safety model

Remote actions require an owner-started session and explicit capability grants. The device owner can pause or disconnect. Requests are bounded and expire; the service does not provide an unauthenticated shell or bypass OS login, elevation prompts, protected desktop surfaces, or native permissions. Shell and input capabilities can still affect files and applications accessible to the local account, so only grant them to a trusted supporter.

Diagnostics-only and assistance scopes are separate: `remote-assistance:diagnostics` and `remote-assistance:control`. Keep OAuth secrets and local Cloudflare state out of git.

## Development

Requirements: Python 3.9+ for the Python components, Node.js 24+ for the pinned WinReach runtime, and Wrangler for Cloudflare development/deployment. macOS-specific sources require macOS and integration in a SwiftUI host application.

```sh
python -m unittest tests.test_remote_support_relay
node --test remote_support/cloudflare/test/worker.test.mjs
npm ci --prefix remote_support/winreach --omit=dev --ignore-scripts --no-audit --no-fund
```

For local relay development, see `remote_support/relay.py`. For Worker configuration and identity-provider setup, see [remote_support/cloudflare/README.md](remote_support/cloudflare/README.md). Never deploy until the OAuth issuer, audience, allowed supporter identity, Worker binding, and scopes have been configured and reviewed.
