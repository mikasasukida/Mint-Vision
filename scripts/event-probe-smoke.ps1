$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$previousStore = $env:MINT_VISION_EVENT_STORE
$testStore = Join-Path $env:TEMP ('mint-vision-events-smoke-' + [guid]::NewGuid().ToString('N') + '.bin')
$env:MINT_VISION_EVENT_STORE = $testStore
Push-Location $projectRoot
try {
    $pythonCheck = @'
import base64, hashlib, hmac, json, sys
from datetime import datetime, timezone
from pathlib import Path
sys.path.insert(0, str(Path("src").resolve()))
import mint_vision_event_probe as probe

secret = "whsec_" + base64.b64encode(bytes(range(32))).decode("ascii")
headers = probe._signing_headers(secret, "evt_test", b"{}", "sub_test")
key = base64.b64decode(secret[6:])
expected = base64.b64encode(hmac.digest(key, ("evt_test." + headers["webhook-timestamp"] + ".").encode() + b"{}", "sha256")).decode()
assert headers["webhook-signature"] == "v1," + expected
assert headers["webhook-id"] == "evt_test"
assert probe._parse_callback_url("https://events.example.com/callback")[0] == "events.example.com"
for bad_url in ("http://events.example.com/callback", "https://127.0.0.1/callback", "https://localhost/callback"):
    try:
        host, _ = probe._parse_callback_url(bad_url)
        if host in ("127.0.0.1", "localhost"):
            probe._resolve_public_addresses(host)
    except probe.ProbeError:
        pass
    else:
        raise AssertionError("unsafe callback URL was accepted")

original_post = probe._post_callback
def fake_post(url, body, request_headers):
    payload = json.loads(body.decode("utf-8"))
    return 200, json.dumps({"challenge": payload["challenge"]}).encode("utf-8")
probe._post_callback = fake_post
params = {
    "name": probe.EVENT_NAME,
    "arguments": {},
    "delivery": {"mode": "webhook", "url": "https://events.example.com/callback", "secret": secret},
    "ttlMs": 1000,
}
before = datetime.now(timezone.utc)
result = probe._events_subscribe(params)
assert result["id"].startswith("sub_") and result["cursor"] is None
state = probe._load_state()
assert len(state["subscriptions"]) == 1 and state["subscriptions"][0]["secret"] == secret
expires = datetime.fromisoformat(state["subscriptions"][0]["expires_at"])
assert 55 <= (expires - before).total_seconds() <= 65
raw_store = probe._store_path().read_bytes()
assert secret.encode() not in raw_store
probe._events_unsubscribe(params)
assert probe._load_state()["subscriptions"] == []
probe._post_callback = original_post
print("PASS: MCP Events capabilities, Standard Webhooks signature, callback URL guards, DPAPI persistence, subscribe and unsubscribe")
'@

    $requests = @(
        '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"mint-vision-event-smoke","version":"0.1.0"}}}',
        '{"jsonrpc":"2.0","method":"notifications/initialized"}',
        '{"jsonrpc":"2.0","id":2,"method":"events/list","params":{}}',
        '{"jsonrpc":"2.0","id":3,"method":"tools/list","params":{}}',
        '{"jsonrpc":"2.0","id":4,"method":"tools/call","params":{"name":"event_probe_status","arguments":{}}}'
    )
    $responses = @($requests | py -3 -u $PSScriptRoot\..\src\mint_vision_event_probe.py | ForEach-Object { $_ | ConvertFrom-Json })
    if ($LASTEXITCODE -ne 0 -or $responses.Count -ne 4) { throw 'MCP Events JSON-RPC smoke sequence failed.' }
    if (-not $responses[0].result.capabilities.events) { throw 'Server did not advertise Events capability.' }
    if ($responses[1].result.events[0].name -ne 'test.event') { throw 'test.event is missing from events/list.' }
    if ($responses[2].result.tools[0].name -ne 'event_probe_status') { throw 'Probe status tool is missing.' }

    $pythonCheck | py -3 -
    if ($LASTEXITCODE -ne 0) { throw 'Event probe cryptographic/storage checks failed.' }
}
finally {
    Pop-Location
    if (Test-Path -LiteralPath $testStore) { Remove-Item -LiteralPath $testStore }
    if ($null -eq $previousStore) { Remove-Item Env:MINT_VISION_EVENT_STORE -ErrorAction SilentlyContinue }
    else { $env:MINT_VISION_EVENT_STORE = $previousStore }
}
