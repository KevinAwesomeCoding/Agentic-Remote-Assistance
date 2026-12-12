# Windows host app

On a Windows x64 machine with Python 3.11, Node.js 24, and Inno Setup 6:

```powershell
./clients/windows/build.ps1
```

The script creates `dist/AgenticRemoteAssistance-windows-x64-setup.exe`. It installs per-user and does not request administrator access. Remote commands therefore run with the standard permissions of the account that launched the app unless the user explicitly starts the app as administrator.

The app asks for the relay URL because this repository does not deploy a relay or store identity-provider credentials. The installer is currently unsigned.
