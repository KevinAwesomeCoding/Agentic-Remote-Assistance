# WinReach MCP runtime

This directory pins the local `winreach-mcp` package and includes its upstream MIT license. The assistance host starts WinReach as a private stdio child process only after the device owner has started an authenticated session and granted shell-command access. The agent connects to the authenticated assistance Worker; it does not connect directly to WinReach.

The bridge keeps WinReach screenshots, computer use, file transfer, HTTP, tunnels, and audit logging disabled. Keep command execution behind explicit owner consent, local pause, bounded runtime/output, and disconnect controls. Never enable WinReach public HTTP or tunnel mode as part of the assistance client.

To update, review a specific upstream release and change `package.json` and `package-lock.json` together. Recheck upstream licensing, defaults, and security documentation before updating.

Upstream project: <https://github.com/GhouI/winreach-mcp>
