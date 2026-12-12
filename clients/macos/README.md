# macOS host app

Build a macOS 14+ app bundle and DMG with:

```sh
RELEASE_VERSION=0.1.0 bash clients/macos/build_app.sh
```

The app asks you for the relay URL because this repository does not deploy a relay or store identity-provider credentials. Add your Worker base URL, without `/mcp`, before starting a session. Only share the pairing code with the intended supporter.

The release DMG contains an ad-hoc signed app and is not notarized. A Developer ID signing and notarization workflow is not configured yet.
