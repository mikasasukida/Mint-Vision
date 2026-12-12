$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$previousLogDir = $env:MINT_VISION_LOG_DIR
$env:MINT_VISION_LOG_DIR = Join-Path $projectRoot 'logs'
Push-Location $projectRoot
try {
    $requests = @(
        '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"mint-vision-smoke","version":"0.1.0"}}}',
        '{"jsonrpc":"2.0","method":"notifications/initialized"}',
        '{"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}}',
        '{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"ping","arguments":{}}}',
        '{"jsonrpc":"2.0","id":4,"method":"tools/call","params":{"name":"ping","arguments":{}}}',
        '{"jsonrpc":"2.0","id":5,"method":"tools/call","params":{"name":"get_time","arguments":{}}}',
        '{"jsonrpc":"2.0","id":6,"method":"tools/call","params":{"name":"get_active_window","arguments":{}}}'
    )

    $output = @($requests | py -3 -u .\src\mint_vision_server.py)
    if ($LASTEXITCODE -ne 0) {
        throw "MCP server exited with code $LASTEXITCODE."
    }
    $responses = @($output | ForEach-Object { $_ | ConvertFrom-Json })
    if ($responses.Count -ne 6) {
        throw "Expected six MCP responses, got $($responses.Count)."
    }

    $toolList = $responses | Where-Object { $_.id -eq 2 }
    $toolNames = @($toolList.result.tools | ForEach-Object { $_.name })
    $requiredNames = @('ping', 'get_time', 'get_active_window', 'capture_screen', 'open_notepad')
    foreach ($name in $requiredNames) {
        if ($name -notin $toolNames) { throw "MCP tool missing: $name" }
    }

    $pingResponses = @($responses | Where-Object { $_.id -in 3, 4 })
    $codes = @($pingResponses | ForEach-Object {
        [regex]::Match($_.result.content[0].text, 'code=([A-F0-9]+)').Groups[1].Value
    })
    if ($codes.Count -ne 2 -or -not $codes[0] -or -not $codes[1] -or $codes[0] -eq $codes[1]) {
        throw 'Ping did not return two different fresh codes.'
    }

    $timeText = ($responses | Where-Object { $_.id -eq 5 }).result.content[0].text
    [void][DateTimeOffset]::Parse($timeText)
    $activeText = ($responses | Where-Object { $_.id -eq 6 }).result.content[0].text
    $activeWindow = $activeText | ConvertFrom-Json
    if (-not $activeWindow.pid -or -not $activeWindow.process_name) {
        throw 'Foreground window metadata did not include a process and PID.'
    }

    $logPath = Join-Path $projectRoot ("logs\phase0-calls-{0}.jsonl" -f (Get-Date -Format 'yyyyMMdd'))
    if (-not (Test-Path $logPath)) { throw 'Local tool-call log was not created.' }
    $logEntries = @(Get-Content $logPath | ForEach-Object { $_ | ConvertFrom-Json })
    $loggedCodes = @($logEntries | Where-Object { $_.tool -eq 'ping' } | ForEach-Object { $_.ping_code })
    foreach ($code in $codes) {
        if ($code -notin $loggedCodes) { throw "Ping code $code is missing from the local log." }
    }
    $activeLog = $logEntries | Where-Object { $_.tool -eq 'get_active_window' } | Select-Object -Last 1
    if ($activeLog.PSObject.Properties.Name -contains 'window_title') {
        throw 'The local log must not persist the foreground window title.'
    }

    Write-Output 'PASS: MCP initialize and required tool discovery'
    Write-Output "PASS: distinct ping codes logged locally ($($codes -join ', '))"
    Write-Output "PASS: local time parsed; foreground process=$($activeWindow.process_name) pid=$($activeWindow.pid)"
    Write-Output 'NOT TESTED: live screenshot capture, Notepad launch, ChatGPT plugin loading, and Dot/voice continuity'
}
finally {
    Pop-Location
    if ($null -eq $previousLogDir) {
        Remove-Item Env:MINT_VISION_LOG_DIR -ErrorAction SilentlyContinue
    }
    else {
        $env:MINT_VISION_LOG_DIR = $previousLogDir
    }
}
