$ErrorActionPreference = 'Stop'

if ($env:OS -ne 'Windows_NT') {
    throw 'Mint Vision local installation requires Windows.'
}

$repoRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$installRoot = Join-Path $env:LOCALAPPDATA 'MintVision'
$skillSource = Join-Path $repoRoot 'skills\mint-vision'
$runtimeSource = Join-Path $repoRoot 'src\mint_vision'
$runtimeTarget = Join-Path $installRoot 'src\mint_vision'
$skillTarget = Join-Path $env:USERPROFILE '.agents\skills\mint-vision'

if (-not (Test-Path -LiteralPath $skillSource)) {
    throw "Skill source not found: $skillSource"
}

New-Item -ItemType Directory -Path $runtimeTarget -Force | Out-Null
New-Item -ItemType Directory -Path $skillTarget -Force | Out-Null
Get-ChildItem -LiteralPath $runtimeSource -Force | Copy-Item -Destination $runtimeTarget -Recurse -Force
Copy-Item -LiteralPath (Join-Path $repoRoot 'pyproject.toml') -Destination $installRoot -Force
Get-ChildItem -LiteralPath $skillSource -Force | Copy-Item -Destination $skillTarget -Recurse -Force

$pythonLauncher = Get-Command py -ErrorAction SilentlyContinue
$pythonCommand = Get-Command python -ErrorAction SilentlyContinue
if ($pythonLauncher) {
    & $pythonLauncher.Source -3 -m venv (Join-Path $installRoot '.venv')
} elseif ($pythonCommand) {
    & $pythonCommand.Source -m venv (Join-Path $installRoot '.venv')
} else {
    throw 'Python 3.11 or later is required. Install CPython, then rerun this script.'
}
if ($LASTEXITCODE -ne 0) { throw 'Could not create the Mint Vision virtual environment.' }

$venvPython = Join-Path $installRoot '.venv\Scripts\python.exe'
$versionText = & $venvPython -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"
if ($LASTEXITCODE -ne 0) { throw 'Could not read the installed Python version.' }
$versionParts = $versionText -split '\.'
if ([int]$versionParts[0] -lt 3 -or ([int]$versionParts[0] -eq 3 -and [int]$versionParts[1] -lt 11)) {
    throw "Python 3.11 or later is required; found $versionText."
}
& $venvPython -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { throw 'Could not prepare pip in the Mint Vision environment.' }
& $venvPython -m pip install -e $installRoot
if ($LASTEXITCODE -ne 0) { throw 'Could not install Mint Vision and its local dependencies.' }

Write-Output "Mint Vision installed to $installRoot"
Write-Output "Local skill installed to $skillTarget"
Write-Output 'Restart the ChatGPT desktop app if Dot does not discover the skill, then connect this computer to Dot.'
