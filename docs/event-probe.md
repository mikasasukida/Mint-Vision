# Dot live-call event probe

## What this proves

The probe sends a fresh random text code to the ChatGPT chat that subscribed to `test.event`. It does not capture the screen. Run it first during a Dot voice call to distinguish proactive event delivery from a normal `tools/call` result. A successful webhook response proves endpoint delivery; only the user's observation that Dot speaks the exact new code in the same active call proves voice-call delivery.

MCP Events is asynchronous and the official documentation describes delivery to the subscribed chat. It does not guarantee that an event will be spoken during an already-active voice call. Record a chat-only result as partial, not live visual sharing.

## Desktop STDIO check

1. In ChatGPT Desktop, add a custom MCP server using STDIO. Use `py.exe` as the startup command, `-3` and the absolute path to `src/mint_vision_event_probe.py` as separate arguments, and the repository root as the working directory.
2. Call `event_probe_status` in the Desktop session. A response confirms the local tool is available in that session. The status tool reports only the number of active subscriptions.
3. Try the voice experiment below. The [MCP Events guide](https://developers.openai.com/plugins/build/mcp-events) documents HTTP transports for event subscriptions. A local STDIO tool response does not establish that Dot can discover or subscribe to the event. If it cannot, record the result and check eligibility for the HTTP connection before retrying.

## Secure MCP Tunnel setup

1. Create an OpenAI Platform tunnel and associate it with the ChatGPT workspace used by Dot. Creating or editing the tunnel requires Tunnels Read + Manage; running it and selecting it in ChatGPT requires Tunnels Read + Use. See the [Secure MCP Tunnel guide](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels).
2. Download the official `tunnel-client` release for Windows x64 and verify its checksum against the release's `SHA256SUMS.txt`.
3. Initialize the local probe profile from this repository:

   ```powershell
   .\scripts\run-event-probe.ps1 init -TunnelId <tunnel_id>
   ```

   This configures the tunnel client to launch `src/mint_vision_event_probe.py` over stdio. The server only exposes the synthetic test event and an event-status tool.
4. Start the tunnel client. The script asks for the runtime API key in a hidden console prompt, runs `doctor`, and starts the client if the checks pass. Keep this PowerShell window open; do not paste the key into chat or a config file:

   ```powershell
   .\scripts\run-event-probe.ps1 start
   ```

5. In an eligible ChatGPT web workspace, open Plugins and add a custom MCP server using the Secure MCP Tunnel connection. Choose the same tunnel and workspace, create the plugin, and check whether `test.event` appears on its detail page. See the [custom MCP connection guide](https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt).

## Run the Dot voice experiment

1. Start a new Dot voice call in the chat that has the event-probe plugin enabled.
2. Say: “薄荷，请在当前聊天订阅 `test.event`。每次收到事件时，用语音准确读出其中的 code。不要调用工具来猜 code。”
3. Confirm Dot says the subscription is active. If needed, ask it to call `event_probe_status`; this tool returns only the subscription count, never a code.
4. In a separate PowerShell window, run the trigger while the voice call remains active:

   ```powershell
   .\scripts\run-event-probe.ps1 emit
   ```

   The script generates a new code outside the chat, sends a signed webhook, and records the event ID, code, callback status, and duration in `logs/mcp-event-probe-YYYYMMDD.jsonl`. It does not print the code into the Dot chat.
5. Record whether the callback returned 2xx, whether Dot spoke the exact code, where the event appeared, measured delay, whether the same voice call stayed active, and whether a separate task or thread appeared. Do not tell Dot the code yourself.
6. Repeat at least three times; every run must use a different code and event ID.
7. Stop the subscription in Dot and confirm the server processes `events/unsubscribe`. Stop the tunnel client with Ctrl+C.

## Decision

- **Text event reaches and is spoken in the active Dot call:** continue by adding a short-lived frame buffer and a frame-read tool that reuses the existing `capture_screen` path; then test a new frame in that same call.
- **Webhook succeeds but Dot only shows a chat update or starts another task:** the event bridge does not meet the live-call requirement. Record that boundary before implementing a screen watcher.
- **Subscription or callback verification fails:** use the returned error category and tunnel-client doctor output to fix the connector path; do not start screen capture during this test.

The probe stores subscription state encrypted with Windows DPAPI in the current user's Local AppData. Its local JSONL log records the random code and delivery status, but not the callback URL or signing secret. Event payloads contain only a random code and timestamp.
