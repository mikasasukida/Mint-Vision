"""Single-user MCP Events probe for testing delivery into a Dot chat.

Run this stdio server through a Secure MCP Tunnel. It deliberately has no
screen-capture tools: the probe first verifies event delivery using fresh text
codes, before any live screen watcher is introduced.
"""

from __future__ import annotations

import base64
import ctypes
from ctypes import wintypes
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import http.client
import ipaddress
import json
import os
from pathlib import Path
import socket
import ssl
import sys
import time
import uuid
from urllib.parse import urlsplit


SERVER_NAME = "mint-vision-event-probe"
SERVER_VERSION = "0.1.0"
PROTOCOL_VERSION = "2025-03-26"
EVENT_NAME = "test.event"
EVENT_TTL = timedelta(hours=1)
MIN_EVENT_TTL = timedelta(minutes=1)
VERIFY_CACHE_TTL = timedelta(minutes=10)
MAX_EVENT_BYTES = 256 * 1024
MAX_CALLBACK_RESPONSE_BYTES = 32 * 1024


EVENT_DEFINITIONS = [
    {
        "name": EVENT_NAME,
        "description": "A local test event with a fresh random code. Use it to verify delivery to this subscribed chat.",
        "delivery": ["webhook"],
        "inputSchema": {
            "type": "object",
            "properties": {},
            "additionalProperties": False,
        },
        "payloadSchema": {
            "type": "object",
            "properties": {
                "code": {"type": "string"},
                "generated_at": {"type": "string", "format": "date-time"},
            },
            "required": ["code", "generated_at"],
            "additionalProperties": False,
        },
    }
]

TOOLS = [
    {
        "name": "event_probe_status",
        "description": "Show whether this local MCP Events probe has an active test.event subscription. Does not send an event or read the screen.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
        "annotations": {
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
    }
]


class ProbeError(RuntimeError):
    def __init__(self, reason: str):
        self.reason = reason
        super().__init__(reason)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _store_path() -> Path:
    configured = os.environ.get("MINT_VISION_EVENT_STORE")
    if configured:
        return Path(configured)
    local_app_data = os.environ.get("LOCALAPPDATA")
    root = Path(local_app_data) if local_app_data else Path.home() / "AppData" / "Local"
    return root / "MintVision" / "mcp-event-subscriptions.bin"


class _DataBlob(ctypes.Structure):
    _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_byte))]


def _dpapi(data: bytes, protect: bool) -> bytes:
    if os.name != "nt":
        raise ProbeError("subscription_store_requires_windows_dpapi")
    source_buffer = ctypes.create_string_buffer(data)
    source = _DataBlob(
        len(data),
        ctypes.cast(source_buffer, ctypes.POINTER(ctypes.c_byte)),
    )
    output = _DataBlob()
    crypt32 = ctypes.WinDLL("Crypt32.dll", use_last_error=True)
    kernel32 = ctypes.WinDLL("Kernel32.dll", use_last_error=True)
    if protect:
        function = crypt32.CryptProtectData
        function.argtypes = [
            ctypes.POINTER(_DataBlob),
            wintypes.LPCWSTR,
            ctypes.POINTER(_DataBlob),
            wintypes.LPVOID,
            wintypes.LPVOID,
            wintypes.DWORD,
            ctypes.POINTER(_DataBlob),
        ]
        function.restype = wintypes.BOOL
        ok = function(ctypes.byref(source), "Mint Vision MCP Event subscriptions", None, None, None, 1, ctypes.byref(output))
    else:
        function = crypt32.CryptUnprotectData
        function.argtypes = [
            ctypes.POINTER(_DataBlob),
            ctypes.POINTER(wintypes.LPWSTR),
            ctypes.POINTER(_DataBlob),
            wintypes.LPVOID,
            wintypes.LPVOID,
            wintypes.DWORD,
            ctypes.POINTER(_DataBlob),
        ]
        function.restype = wintypes.BOOL
        description = wintypes.LPWSTR()
        ok = function(ctypes.byref(source), ctypes.byref(description), None, None, None, 1, ctypes.byref(output))
        if description:
            kernel32.LocalFree.argtypes = [wintypes.HLOCAL]
            kernel32.LocalFree.restype = wintypes.HLOCAL
            kernel32.LocalFree(description)
    if not ok:
        raise ProbeError("subscription_store_dpapi_failed")
    try:
        return ctypes.string_at(output.pbData, output.cbData)
    finally:
        kernel32.LocalFree.argtypes = [wintypes.HLOCAL]
        kernel32.LocalFree.restype = wintypes.HLOCAL
        kernel32.LocalFree(output.pbData)


def _load_state() -> dict:
    path = _store_path()
    if not path.exists():
        return {"subscriptions": [], "verified_callbacks": {}}
    try:
        cleartext = _dpapi(path.read_bytes(), protect=False)
        value = json.loads(cleartext.decode("utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError, ProbeError):
        raise ProbeError("subscription_store_unreadable") from None
    if not isinstance(value, dict):
        raise ProbeError("subscription_store_unreadable")
    value.setdefault("subscriptions", [])
    value.setdefault("verified_callbacks", {})
    return value


def _save_state(state: dict) -> None:
    path = _store_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    protected = _dpapi(
        json.dumps(state, ensure_ascii=False, separators=(",", ":")).encode("utf-8"),
        protect=True,
    )
    temp_path = path.with_name(path.name + ".tmp")
    try:
        temp_path.write_bytes(protected)
        os.replace(temp_path, path)
    finally:
        try:
            temp_path.unlink(missing_ok=True)
        except OSError:
            pass


def _canonical_json(value: object) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def _subscription_id(url: str, name: str, arguments: dict) -> str:
    # This probe is single-user and local; the callback URL scopes the identity.
    identity = b"mint-vision-single-user\0" + url.encode("utf-8") + b"\0" + name.encode("utf-8") + b"\0" + _canonical_json(arguments)
    return "sub_" + hashlib.sha256(identity).hexdigest()[:32]


def _validate_secret(secret: object) -> str:
    if not isinstance(secret, str) or not secret.startswith("whsec_"):
        raise ProbeError("invalid_signing_secret")
    encoded = secret[6:]
    try:
        key = base64.b64decode(encoded, validate=True)
    except (ValueError, base64.binascii.Error):
        raise ProbeError("invalid_signing_secret") from None
    if not 24 <= len(key) <= 64:
        raise ProbeError("invalid_signing_secret")
    return secret


def _parse_callback_url(url: object):
    if not isinstance(url, str) or len(url) > 2048 or any(ord(char) < 32 or ord(char) == 127 for char in url):
        raise ProbeError("invalid_callback_url")
    try:
        target = urlsplit(url)
        port = target.port or 443
    except ValueError:
        raise ProbeError("invalid_callback_url") from None
    if (
        target.scheme.lower() != "https"
        or not target.hostname
        or target.username is not None
        or target.password is not None
        or target.fragment
        or port != 443
    ):
        raise ProbeError("invalid_callback_url")
    host = target.hostname
    try:
        address = ipaddress.ip_address(host)
        host_ascii = address.compressed
    except ValueError:
        try:
            host_ascii = host.encode("idna").decode("ascii").lower()
        except UnicodeError:
            raise ProbeError("invalid_callback_url") from None
    path = target.path or "/"
    if target.query:
        path += "?" + target.query
    return host_ascii, path


def _resolve_public_addresses(host: str) -> list[str]:
    try:
        literal = ipaddress.ip_address(host)
        addresses = [literal.compressed]
    except ValueError:
        try:
            rows = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM, proto=socket.IPPROTO_TCP)
            addresses = list(dict.fromkeys(row[4][0] for row in rows))
        except OSError:
            raise ProbeError("callback_dns_failed") from None
    if not addresses:
        raise ProbeError("callback_dns_failed")
    for value in addresses:
        address = ipaddress.ip_address(value.split("%", 1)[0])
        if not address.is_global:
            raise ProbeError("callback_destination_not_public")
    return addresses


class _PinnedHTTPSConnection(http.client.HTTPSConnection):
    def __init__(self, host: str, pinned_address: str):
        self._pinned_address = pinned_address
        self._ssl_context = ssl.create_default_context()
        super().__init__(host, 443, timeout=10, context=self._ssl_context)

    def connect(self) -> None:
        raw = socket.create_connection((self._pinned_address, self.port), timeout=self.timeout)
        try:
            self.sock = self._ssl_context.wrap_socket(raw, server_hostname=self.host)
        except Exception:
            raw.close()
            raise


def _post_callback(url: str, body: bytes, headers: dict[str, str]) -> tuple[int, bytes]:
    host, path = _parse_callback_url(url)
    addresses = _resolve_public_addresses(host)
    failures: list[Exception] = []
    for address in addresses:
        connection = _PinnedHTTPSConnection(host, address)
        try:
            connection.request("POST", path, body=body, headers=headers)
            response = connection.getresponse()
            response_body = response.read(MAX_CALLBACK_RESPONSE_BYTES + 1)
            if len(response_body) > MAX_CALLBACK_RESPONSE_BYTES:
                raise ProbeError("callback_response_too_large")
            if 300 <= response.status < 400:
                raise ProbeError("callback_redirect_blocked")
            return response.status, response_body
        except ProbeError:
            raise
        except (OSError, ssl.SSLError, http.client.HTTPException) as exc:
            failures.append(exc)
        finally:
            connection.close()
    raise ProbeError("callback_request_failed") from (failures[-1] if failures else None)


def _signing_headers(secret: str, message_id: str, body: bytes, subscription_id: str) -> dict[str, str]:
    key = base64.b64decode(secret[6:], validate=True)
    timestamp = str(int(time.time()))
    signed = message_id.encode("utf-8") + b"." + timestamp.encode("ascii") + b"." + body
    signature = base64.b64encode(hmac.digest(key, signed, "sha256")).decode("ascii")
    return {
        "Content-Type": "application/json",
        "webhook-id": message_id,
        "webhook-timestamp": timestamp,
        "webhook-signature": "v1," + signature,
        "X-MCP-Subscription-Id": subscription_id,
    }


def _verify_callback(url: str, secret: str, subscription_id: str) -> None:
    challenge = uuid.uuid4().hex
    message_id = "msg_verification_" + uuid.uuid4().hex
    body = _canonical_json({"type": "verification", "challenge": challenge})
    headers = _signing_headers(secret, message_id, body, subscription_id)
    status, response_body = _post_callback(url, body, headers)
    if not 200 <= status < 300:
        raise ProbeError("callback_verification_non_2xx")
    try:
        response = json.loads(response_body.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError):
        raise ProbeError("callback_verification_invalid_json") from None
    echoed = response.get("challenge") if isinstance(response, dict) else None
    if not isinstance(echoed, str) or not hmac.compare_digest(echoed, challenge):
        raise ProbeError("callback_verification_challenge_failed")


def _send_event(subscription: dict, event: dict) -> int:
    body = json.dumps(event, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")
    if len(body) > MAX_EVENT_BYTES:
        raise ProbeError("event_payload_too_large")
    headers = _signing_headers(subscription["secret"], event["eventId"], body, subscription["id"])
    status, _response_body = _post_callback(subscription["url"], body, headers)
    return status


def _active_subscriptions(state: dict, now: datetime | None = None) -> list[dict]:
    now = now or _now()
    subscriptions = state.get("subscriptions", [])
    active = []
    for item in subscriptions:
        if not isinstance(item, dict) or item.get("name") != EVENT_NAME:
            continue
        expiry = item.get("expires_at")
        if not isinstance(expiry, str):
            continue
        try:
            if datetime.fromisoformat(expiry.replace("Z", "+00:00")) > now:
                active.append(item)
        except ValueError:
            continue
    if len(active) != len(subscriptions):
        state["subscriptions"] = active
        _save_state(state)
    return active


def _events_subscribe(params: object) -> dict:
    if not isinstance(params, dict):
        raise ProbeError("invalid_subscription")
    name = params.get("name")
    arguments = params.get("arguments", {})
    delivery = params.get("delivery")
    if name != EVENT_NAME or arguments != {} or not isinstance(delivery, dict) or delivery.get("mode") != "webhook":
        raise ProbeError("unsupported_subscription")
    url = delivery.get("url")
    _parse_callback_url(url)
    secret = _validate_secret(delivery.get("secret"))
    subscription_id = _subscription_id(url, name, arguments)
    now = _now()
    requested_ttl_ms = params.get("ttlMs")
    if requested_ttl_ms is None:
        granted_ttl = EVENT_TTL
    elif isinstance(requested_ttl_ms, bool) or not isinstance(requested_ttl_ms, int) or requested_ttl_ms <= 0:
        raise ProbeError("invalid_subscription_ttl")
    else:
        requested_ttl = timedelta(milliseconds=requested_ttl_ms)
        granted_ttl = min(EVENT_TTL, max(MIN_EVENT_TTL, requested_ttl))
    expires_at = now + granted_ttl
    state = _load_state()
    verified = state.get("verified_callbacks", {}).get(url)
    verified_at = None
    secret_fingerprint = hashlib.sha256(secret.encode("ascii")).hexdigest()
    if isinstance(verified, dict) and verified.get("secret_fingerprint") == secret_fingerprint:
        try:
            verified_at = datetime.fromisoformat(verified.get("at", "").replace("Z", "+00:00"))
        except ValueError:
            verified_at = None
    if verified_at is None or now - verified_at > VERIFY_CACHE_TTL:
        _verify_callback(url, secret, subscription_id)
        state.setdefault("verified_callbacks", {})[url] = {
            "at": now.isoformat(timespec="seconds"),
            "secret_fingerprint": secret_fingerprint,
        }

    subscription = {
        "id": subscription_id,
        "name": name,
        "arguments": {},
        "url": url,
        "secret": secret,
        "expires_at": expires_at.isoformat(timespec="seconds"),
    }
    kept = [item for item in state.get("subscriptions", []) if item.get("id") != subscription_id]
    kept.append(subscription)
    state["subscriptions"] = kept
    _save_state(state)
    return {
        "id": subscription_id,
        "refreshBefore": expires_at.isoformat(timespec="seconds").replace("+00:00", "Z"),
        "cursor": None,
        "truncated": False,
    }


def _events_unsubscribe(params: object) -> dict:
    if not isinstance(params, dict):
        return {}
    name = params.get("name")
    arguments = params.get("arguments", {})
    delivery = params.get("delivery")
    url = delivery.get("url") if isinstance(delivery, dict) else None
    if name != EVENT_NAME or arguments != {} or not isinstance(url, str):
        return {}
    target_id = _subscription_id(url, name, arguments)
    state = _load_state()
    state["subscriptions"] = [item for item in state.get("subscriptions", []) if item.get("id") != target_id]
    _save_state(state)
    return {}


def _tool_status() -> dict:
    state = _load_state()
    active = _active_subscriptions(state)
    return {
        "content": [{
            "type": "text",
            "text": json.dumps({"event": EVENT_NAME, "active_subscriptions": len(active)}, ensure_ascii=False),
        }]
    }


def _rpc_error(request_id: object, code: int, message: str, data: dict | None = None) -> dict:
    error: dict = {"code": code, "message": message}
    if data is not None:
        error["data"] = data
    return {"jsonrpc": "2.0", "id": request_id, "error": error}


def _dispatch(message: dict) -> dict | None:
    if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
        return _rpc_error(None, -32600, "Invalid JSON-RPC request")
    method = message.get("method")
    request_id = message.get("id")
    params = message.get("params") or {}
    if not isinstance(method, str):
        return _rpc_error(request_id, -32600, "Missing method")
    if request_id is None and method.startswith("notifications/"):
        return None
    if method == "initialize":
        result = {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {"events": {}, "tools": {"listChanged": False}},
            "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
            "instructions": "This probe sends only synthetic test.event text payloads. It has no screen capture or computer-control tools.",
        }
        return {"jsonrpc": "2.0", "id": request_id, "result": result}
    if method == "ping":
        return {"jsonrpc": "2.0", "id": request_id, "result": {}}
    if method == "events/list":
        return {"jsonrpc": "2.0", "id": request_id, "result": {"events": EVENT_DEFINITIONS}}
    if method == "events/subscribe":
        try:
            result = _events_subscribe(params)
            return {"jsonrpc": "2.0", "id": request_id, "result": result}
        except ProbeError as exc:
            return _rpc_error(request_id, -32015, "CallbackEndpointError", {"reason": exc.reason})
    if method == "events/unsubscribe":
        try:
            result = _events_unsubscribe(params)
            return {"jsonrpc": "2.0", "id": request_id, "result": result}
        except ProbeError:
            return _rpc_error(request_id, -32602, "Invalid subscription parameters")
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": request_id, "result": {"tools": TOOLS}}
    if method == "tools/call":
        name = params.get("name") if isinstance(params, dict) else None
        if name != "event_probe_status":
            return {"jsonrpc": "2.0", "id": request_id, "result": {"content": [{"type": "text", "text": "Unknown event probe tool."}], "isError": True}}
        try:
            result = _tool_status()
            return {"jsonrpc": "2.0", "id": request_id, "result": result}
        except ProbeError as exc:
            return {"jsonrpc": "2.0", "id": request_id, "result": {"content": [{"type": "text", "text": exc.reason}], "isError": True}}
    if method in {"resources/list", "prompts/list"}:
        key = "resources" if method == "resources/list" else "prompts"
        return {"jsonrpc": "2.0", "id": request_id, "result": {key: []}}
    return _rpc_error(request_id, -32601, f"Method not found: {method}")


def _event_log_path() -> Path:
    configured = os.environ.get("MINT_VISION_LOG_DIR")
    root = Path(configured) if configured else Path(__file__).resolve().parents[1] / "logs"
    return root / f"mcp-event-probe-{datetime.now().astimezone():%Y%m%d}.jsonl"


def _append_event_log(entry: dict) -> None:
    path = _event_log_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(entry, ensure_ascii=False, separators=(",", ":")) + "\n")
        stream.flush()


def emit_test_event() -> int:
    if os.name != "nt":
        print("This event probe uses Windows DPAPI and runs on Windows only.", file=sys.stderr)
        return 2
    try:
        state = _load_state()
        subscriptions = _active_subscriptions(state)
        if not subscriptions:
            print("No active test.event subscription. Subscribe from the Dot chat first.", file=sys.stderr)
            return 2
        code = uuid.uuid4().hex[:12].upper()
        event_id = "evt_" + uuid.uuid4().hex
        generated_at = datetime.now().astimezone().isoformat(timespec="milliseconds")
        event = {
            "eventId": event_id,
            "name": EVENT_NAME,
            "timestamp": datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
            "data": {"code": code, "generated_at": generated_at},
            "cursor": None,
        }
        accepted = 0
        results = []
        started = time.perf_counter()
        for subscription in subscriptions:
            try:
                status = _send_event(subscription, event)
                ok = 200 <= status < 300
                accepted += int(ok)
                results.append({"accepted": ok, "status": status})
            except ProbeError as exc:
                results.append({"accepted": False, "error": exc.reason})
        elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
        _append_event_log({
            "timestamp_local": datetime.now().astimezone().isoformat(timespec="milliseconds"),
            "event_id": event_id,
            "event_name": EVENT_NAME,
            "code": code,
            "subscription_count": len(subscriptions),
            "accepted_count": accepted,
            "results": results,
            "duration_ms": elapsed_ms,
        })
        print(json.dumps({"event_id": event_id, "code": code, "accepted_count": accepted, "subscription_count": len(subscriptions), "duration_ms": elapsed_ms, "results": results}, ensure_ascii=False))
        return 0 if accepted else 1
    except ProbeError as exc:
        print(exc.reason, file=sys.stderr)
        return 2


def main() -> int:
    if len(sys.argv) > 1 and sys.argv[1] == "emit":
        return emit_test_event()
    if os.name != "nt":
        sys.stderr.write("Mint Vision MCP Event probe requires Windows.\n")
        return 2
    for line in sys.stdin.buffer:
        try:
            message = json.loads(line.decode("utf-8"))
            response = _dispatch(message)
            if response is not None:
                sys.stdout.write(json.dumps(response, ensure_ascii=False, separators=(",", ":")) + "\n")
                sys.stdout.flush()
        except json.JSONDecodeError:
            response = _rpc_error(None, -32700, "Parse error")
            sys.stdout.write(json.dumps(response, separators=(",", ":")) + "\n")
            sys.stdout.flush()
        except Exception as exc:
            sys.stderr.write(f"Mint Vision event probe internal error: {exc.__class__.__name__}\n")
            sys.stderr.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
