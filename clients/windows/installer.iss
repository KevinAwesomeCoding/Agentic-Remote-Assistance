#ifndef MyAppVersion
  #define MyAppVersion "0.1.0-alpha.1"
#endif
#define DistDir GetEnv("GITHUB_WORKSPACE") + "\dist\AgenticRemoteAssistance"

[Setup]
AppId={{D86DC586-01EC-40DC-BB79-65AB8E4018D4}
AppName=Agentic Remote Assistance
AppVersion={#MyAppVersion}
AppPublisher=Agentic Remote Assistance
DefaultDirName={localappdata}\Programs\Agentic Remote Assistance
DefaultGroupName=Agentic Remote Assistance
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\..\dist
OutputBaseFilename=AgenticRemoteAssistance-windows-x64-setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64
ArchitecturesAllowed=x64
UninstallDisplayIcon={app}\AgenticRemoteAssistance.exe

[Files]
Source: "{#DistDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Agentic Remote Assistance"; Filename: "{app}\AgenticRemoteAssistance.exe"
Name: "{autodesktop}\Agentic Remote Assistance"; Filename: "{app}\AgenticRemoteAssistance.exe"

[Run]
Filename: "{app}\AgenticRemoteAssistance.exe"; Description: "Launch Agentic Remote Assistance"; Flags: postinstall nowait skipifsilent
