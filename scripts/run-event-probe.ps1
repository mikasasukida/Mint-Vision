param(
    [ValidateSet('init', 'doctor', 'run', 'start', 'emit')]
    [string]$Action = 'run',
    [string]$TunnelId
)

$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$serverPath = Join-Path $projectRoot 'src\mint_vision_event_probe.py'
$tunnelServerPath = $serverPath.Replace('\', '/')
$profile = 'mint-vision-event-probe'
$localTunnelClient = Join-Path $env:LOCALAPPDATA 'MintVision\tools\tunnel-client\v0.0.23\tunnel-client.exe'
$pathTunnelClient = Get-Command tunnel-client -ErrorAction SilentlyContinue
$tunnelClient = if ($pathTunnelClient) { $pathTunnelClient.Source } elseif (Test-Path -LiteralPath $localTunnelClient) { $localTunnelClient } else { $null }

function Read-HiddenValue([string]$Prompt) {
    $secureValue = Read-Host -Prompt $Prompt -AsSecureString
    $pointer = [IntPtr]::Zero
    try {
        $pointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secureValue)
        return [Runtime.InteropServices.Marshal]::PtrToStringBSTR($pointer)
    }
    finally {
        if ($pointer -ne [IntPtr]::Zero) {
            [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($pointer)
        }
        if ($secureValue) { $secureValue.Dispose() }
    }
}

if ($Action -eq 'emit') {
    Push-Location $projectRoot
    try {
        py -3 $serverPath emit
        exit $LASTEXITCODE
    }
    finally { Pop-Location }
}

if (-not $tunnelClient) {
    throw 'tunnel-client is not installed. Install the official client from https://github.com/openai/tunnel-client/releases/latest first.'
}

if ($Action -eq 'init') {
    if (-not $TunnelId) { $TunnelId = Read-Host 'OpenAI Platform tunnel_id' }
    if (-not $TunnelId) { throw 'A tunnel_id is required.' }
    $mcpCommand = 'py -3 "' + $tunnelServerPath + '"'
    & $tunnelClient init --sample sample_mcp_stdio_local --profile $profile --tunnel-id $TunnelId --mcp-command $mcpCommand
    exit $LASTEXITCODE
}

$apiKey = Read-HiddenValue 'OpenAI Platform runtime API key (input hidden): '
if (-not $apiKey) { throw 'A runtime API key is required.' }
$env:CONTROL_PLANE_API_KEY = $apiKey
$apiKey = $null
try {
    if ($Action -eq 'doctor') {
        & $tunnelClient doctor --profile $profile --explain
    }
    elseif ($Action -eq 'start') {
        & $tunnelClient doctor --profile $profile --explain
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
        & $tunnelClient run --profile $profile
    }
    else {
        & $tunnelClient run --profile $profile
    }
    exit $LASTEXITCODE
}
finally {
    Remove-Item Env:CONTROL_PLANE_API_KEY -ErrorAction SilentlyContinue
}
