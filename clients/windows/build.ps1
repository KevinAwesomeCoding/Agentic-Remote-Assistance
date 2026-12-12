$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
Set-Location $repo
$python = (Get-Command python -ErrorAction Stop).Source
$pythonArgs = @()
& $python @pythonArgs -m pip install --upgrade pip
& $python @pythonArgs -m pip install -r requirements.txt 'pyinstaller>=6.10,<7'
if ($LASTEXITCODE -ne 0) { throw 'Python dependency installation failed.' }
$node = Get-Command node -ErrorAction SilentlyContinue
if (-not $node) { throw 'Node.js 24 or newer is required to package the command runtime.' }
$nodeMajor = (& $node.Source --version).Trim().TrimStart('v').Split('.')[0]
if ([int]$nodeMajor -lt 24) { throw 'Node.js 24 or newer is required.' }
& npm ci --prefix remote_support/winreach --omit=dev --ignore-scripts --no-audit --no-fund
if ($LASTEXITCODE -ne 0) { throw 'Installing the pinned WinReach runtime failed.' }
New-Item -ItemType Directory -Force build/WinReach, dist | Out-Null
Copy-Item -LiteralPath $node.Source -Destination build/WinReach/node.exe -Force
& $python @pythonArgs -m PyInstaller --noconfirm --clean --windowed --onedir --name AgenticRemoteAssistance `
    --hidden-import PyQt6.sip `
    --add-binary 'build/WinReach/node.exe;WinReach' `
    --add-data 'remote_support/winreach/node_modules;WinReach/node_modules' `
    clients/windows/host_app.py
if ($LASTEXITCODE -ne 0) { throw 'Windows application packaging failed.' }
$env:GITHUB_WORKSPACE = $repo
$version = if ($env:APP_VERSION) { $env:APP_VERSION } else { '0.1.0-alpha.1' }
$installer = Join-Path ${env:ProgramFiles(x86)} 'Inno Setup 6\ISCC.exe'
if (-not (Test-Path $installer)) { choco install innosetup --yes --no-progress }
if (-not (Test-Path $installer)) { throw 'Inno Setup was not installed.' }
& $installer "/DMyAppVersion=$version" clients/windows/installer.iss
if ($LASTEXITCODE -ne 0) { throw 'Windows installer creation failed.' }
