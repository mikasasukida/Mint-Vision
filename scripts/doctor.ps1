$ErrorActionPreference = 'Stop'
$python = Join-Path $env:LOCALAPPDATA 'MintVision\.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) {
    throw 'Mint Vision is not installed. Run scripts/install-local-skill.ps1 first.'
}
& $python -m mint_vision.cli status
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
