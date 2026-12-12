# Integration boundary

This repository owns the assistance protocol and host adapters. Game Installer keeps its existing copy so its current release remains intact. The code in this repository was copied as a focused starting point; changes here do not automatically update Game Installer.

## Current boundary

- The Worker and Durable Object are independent deployable service code. Configure a new Worker and identity-provider resource before deployment; this repo does not include credentials or account state.
- The Windows adapter and Python relay client are extracted from the installer package. The settings/session UI and some packaging references still live in the installer application.
- The macOS Swift sources are extracted from the current SwiftUI app and need a host app target, privacy descriptions, and permission onboarding before they form a standalone macOS client.
- The WinReach child process is a local implementation detail and must remain behind owner consent and pause/disconnect controls. Its HTTP, tunnel, file transfer, screenshot, input, and audit features remain disabled.

## Next extraction steps

1. Define a small cross-platform host-client interface and configuration format.
2. Move Windows pairing/session UI out of the installer's main window code into a dedicated client package.
3. Add a standalone macOS Swift package/app target for the extracted sources.
4. Replace application-specific labels and packaging paths with product-level configuration.
5. Add release and deployment instructions after a two-device integration run.

Until those steps are complete, treat this as a focused source repository for the agentic assistance system, not as a ready-to-install remote-support product.
