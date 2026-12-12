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

function Test-RuntimeKeyForTunnel([string]$TunnelIdentifier) {
    $savedAdminKey = $env:OPENAI_ADMIN_KEY
    Remove-Item Env:OPENAI_ADMIN_KEY -ErrorAction SilentlyContinue
    try {
        $lookupOutput = & $tunnelClient admin tunnels get $TunnelIdentifier 2>&1
        $lookupExitCode = $LASTEXITCODE
    }
    finally {
        if ($null -ne $savedAdminKey) {
            $env:OPENAI_ADMIN_KEY = $savedAdminKey
        }
        else {
            Remove-Item Env:OPENAI_ADMIN_KEY -ErrorAction SilentlyContinue
        }
    }

    if ($lookupExitCode -ne 0) {
        $diagnostic = $lookupOutput | Out-String
        if ($diagnostic -match '(?i)\b401\b|invalid_api_key') {
            throw 'The runtime API key was rejected. Use a valid Runtime API key and enter its full secret at the hidden prompt.'
        }
        if ($diagnostic -match '(?i)\b403\b|permission') {
            throw 'The runtime API key cannot read this tunnel. Grant Tunnels Read + Use, then retry.'
        }
        throw 'The one-time runtime-key check failed. Confirm the tunnel ID and network, then retry.'
    }

    Write-Host 'CHECK runtime_api_key_read     PASS tunnel metadata lookup'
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

        $profilePath = Join-Path $env:APPDATA ("tunnel-client\$profile.yaml")
        if (-not (Test-Path -LiteralPath $profilePath)) { throw 'Tunnel profile was not found.' }
        $profileText = [System.IO.File]::ReadAllText($profilePath)
        $tunnelIdMatch = [System.Text.RegularExpressions.Regex]::Match($profileText, '(?m)^\s*tunnel_id:\s*"?([^"\s]+)"?\s*$')
        if (-not $tunnelIdMatch.Success) { throw 'The tunnel_id could not be read from the profile.' }
        Test-RuntimeKeyForTunnel $tunnelIdMatch.Groups[1].Value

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
