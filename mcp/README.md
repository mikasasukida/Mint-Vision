# MCP package notes

The ChatGPT desktop plugin schema requires its MCP launch mapping at the plugin root, so the active configuration is [`../mcp.json`](../mcp.json). It launches [`../src/mint_vision_server.py`](../src/mint_vision_server.py) as a local stdio server. This on-demand capture plugin remains unchanged.

## Synthetic MCP Events probe

[`../src/mint_vision_event_probe.py`](../src/mint_vision_event_probe.py) is a separate stdio server for the official Secure MCP Tunnel experiment. Configure it with `tunnel-client init --sample sample_mcp_stdio_local`; it advertises only the synthetic `test.event` and `event_probe_status`. It has no screen or computer-control tools. Use [../docs/event-probe.md](../docs/event-probe.md) for setup and the live Dot voice procedure.
