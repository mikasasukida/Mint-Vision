# MCP package notes

The ChatGPT desktop plugin schema requires its MCP launch mapping at the plugin root, so the active configuration is [`../mcp.json`](../mcp.json). It launches [`../src/mint_vision_server.py`](../src/mint_vision_server.py) as a local stdio server. Phase 1 still uses this single bridge process; no HTTP listener or background capture process is started.
