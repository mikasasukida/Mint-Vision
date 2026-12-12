# 本地 MCP 冒烟检查

运行 `../scripts/phase0-smoke.ps1` 可复查 MCP 握手、工具发现、随机码/日志、系统时间和前台窗口读取。它不采集截图、不启动 Notepad，也不证明 Dot 语音会话可用。Phase 1 的真实显示器与截图验证需由用户明确发起，详见 [`../docs/test-results.md`](../docs/test-results.md)。

本阶段重点仍是经 ChatGPT Desktop/Mint 真实调用 MCP 工具。按 [../docs/test-results.md](../docs/test-results.md) 执行并记录。脚本不模拟语音调用，也不捕获屏幕或启动应用。
