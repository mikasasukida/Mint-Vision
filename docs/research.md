# 技术调查

调查日期：2026-12-12（UTC+8）。随 OpenAI 客户端版本、账号 rollout、工作区策略和 Screenpipe 发布变化，需要在每次语音实验前复查。

## OpenAI Dot、ChatGPT Desktop 与扩展接口

| 方向 | 当前证据 | 结论与边界 |
|---|---|---|
| Dot 运行方式 | **官方文档**：Dot 在云端运行，有自己的云电脑；连接本机是可选权限。启用本机访问后，Dot 可从任意消息渠道使用该电脑，但本机工作可能创建单独的 Work/Codex 任务。Dot 也能使用为账号安装、启用且权限匹配的插件。 | 本机任务是独立任务/线程。语音通话期间 Dot 可继续工作，但这不等同于同一语音回合的工具调用。 |
| Local Skills | **官方文档**：Dot 可用已连接电脑上的本地技能；技能是 `SKILL.md` 工作流，可附带资源与脚本。Skills 可打包进插件；本机聊天线程和 Work/Codex 的支持面不同。 | 适合作为优先路线，但技能本身是指令/工作流，不自动等于模型可调用的实时函数。具体脚本执行上下文和权限需实测。 |
| MCP | **官方文档**：Desktop 插件可以包含在本机运行的 MCP 应用；本地 stdio MCP 插件标记为 Desktop only，只能在本地运行的会话中调用。可用仓库级 marketplace 做本地测试。 | 比“网页上连接 localhost”更直接。已在本项目提供 repo-local 插件与 stdio server 配置；用户需在 Desktop 中启用并实测。普通自定义 MCP 连接器不直接连 localhost，应使用官方 Secure MCP Tunnel 或受支持的本机插件路径。 |
| 实时语音 | **官方文档**：ChatGPT Voice 可在桌面 Chat、Work、Codex 中使用；Dot 可在桌面端通话，通话时可继续发文本。Voice 可协调独立任务并将进度、阻塞项和结果带回语音对话。Voice 文档的“看我看到的内容”明确写的是 macOS Screen context。 | 已记录本机 MCP `ping()` 在 Dot 通话中返回且通话未中断。Windows Appshots 是用户触发的单次窗口附件；官方文档未描述 Windows 持续屏幕共享，也未说明 Appshot 在活跃 Dot 通话中会被语音回合读取。 |
| 会话机制 | **官方文档**：Chat、Work 和 Codex 是不同体验；Codex 历史独立。Dot 可创建单独的本机 Work/Codex 任务。 | 不能将跨设备继续同一任务或“Dot 委派任务”当作语音线程内同步工具调用。 |
| 任务调度 | **官方文档**：Voice 可启动或跟进独立任务，并在工作继续时保持对话；Dot 可协调 Work/Codex，任务在本机执行时要求本机在线和桌面应用打开。 | 语音与长任务调度有官方支持；具体 Dot 账号、Local MCP 工具是否能被新任务使用，仍需本机验证。 |
| 数据回传 | **官方文档**：Voice 会把委派任务的进度、阻塞项和结果带回语音对话；Dot 通话中可同时输入文本。MCP Events 事件送达订阅该事件的 chat 并按用户指令处理。 | 上述任务回传不等于把任意本地 MCP 图像插入活动语音回合。MCP Events 是异步事件处理；其是否能在当前通话内语音播报仍未知。 |
| 权限 | **官方文档**：连接本机需要用户在 Dot profile 的 Computers 中确认 Allow access；本机工作可能需要屏幕/音频录制及 Accessibility 权限；插件保留其 app 权限和写入确认约束。 | Phase 0 仅申请前台窗口、屏幕读取；启动记事本只在明确请求时调用。尚未调用或更改客户端权限设置。 |

### 本机客户端观察

- **本机观察，2026-12-12**：当前进程为 `C:\Program Files\WindowsApps\OpenAI.Codex_26.1209.2770.0_x64__2p2nqsd0c76g0\app\ChatGPT.exe`；Appx 包版本 `26.1209.2770.0`。该安装显示为新的 ChatGPT Windows 桌面应用包 `OpenAI.Codex`。
- **本机观察**：系统安装了 Codex Primary Runtime 包 `26.1209.891.0` 和 `26.1210.742.0`。不能仅凭包存在判断功能开关、Dot 连接状态或账号 rollout。
- **本机观察**：当前用户 Codex 配置中有 `cua_repl` 与 `node_repl` MCP server 名称；未发现 Screenpipe 或 Mint Vision 条目。该 Codex host 配置不能证明 Dot 的工具权限或本地插件状态。
- 未能从安全的只读本机观察确定 Dot 的 Allow access 状态、Voice 账号可用性或本机插件是否已启用；这些状态应在客户端 UI 中确认。

## Screenpipe

### 能力

- **上游 README**：支持 Windows 10/11 原生桌面安装；事件驱动捕获屏幕和可访问性树，在不可用时 OCR 兜底；有多显示器支持声明、localhost REST API（默认 3030）和 MCP server。
- API 参考列出 `/search`、`/frames/{id}`、`/frames/{id}/text`、`/frames/{id}/ocr`、`/frames/{id}/context`、`/frames/{id}/elements`、`/elements`、`/health`、`/vision/list` 等接口。OCR 可作为无障碍文本缺失时的后备。
- MCP 文档列出 `search-content`、`get-screenshot(frame_id)`、`frame-context` 等能力；截图工具会取已有录制 frame。该语义与“调用时抓一张当前截图”不同，可能有捕获延迟。
- README 估算资源约 5–20% CPU、0.5–3 GB RAM，实际依机器、设置和本地语音/AI功能而变；这是上游估值，不是本机测量。
- 支持应用/窗口 allow/deny filter、内容类型限制、时间范围、endpoint gating；录像、音频、云 AI、转写、同步等功能和隐私数据流需分别配置。默认本地保存不等于数据永不离开设备。

### 与 Mint Vision 的判断

Screenpipe 是 Phase 1 候选，不是 Phase 0 依赖。它适合事件驱动活动历史、OCR、可访问性数据和多屏捕获；代价是常驻录制服务、明显高于单次 Windows API 截图的资源预算、历史数据保留与应用过滤配置。Phase 0 先用一次性 Win32 截图与前台窗口 API 验证 Dot 工具回路，再基于真实延迟/资源测量决定是否装 Screenpipe。

## OCR provider check

- **官方确认（Microsoft）**：[`Windows.Media.Ocr`](https://learn.microsoft.com/en-us/uwp/api/windows.media.ocr) 提供从图像读取文字的 OCR API；该命名空间明确注明仅支持具有 MSIX package identity 的桌面应用。其 [`OcrEngine`](https://learn.microsoft.com/en-us/uwp/api/windows.media.ocr.ocrengine) 接受 `SoftwareBitmap`，并以 `RecognizeAsync` 返回行、词及位置等结构化结果。
- **本机架构事实**：当前插件通过 `py -3` 启动常规 Python MCP stdio 进程，不是 MSIX 应用。因此不能直接假定在当前 server 进程中调用 Windows OCR 可行。若选择此 API，需要一个带 package identity 的辅助应用/进程，并定义 MCP 与辅助进程之间的数据传递；这会增加发布、权限及维护复杂度。
- **第三方绑定**：PyWinRT 为 Windows Runtime API 提供 Python 投影，按命名空间分别安装包；当前说明要求 CPython 3.11+。它只解决 Python 到 WinRT API 的绑定问题，不能消除 Microsoft 文档所述的 MSIX 身份要求。增加该依赖前还须验证语言包、图片输入适配、运行分发和实际识别质量。
- **语言支持限制**：`OcrEngine` 暴露设备上可用的 recognizer languages。中文 OCR 不能仅由 API 存在推断为本机可用，需读取目标设备可用语言并用实际屏幕文字验证。
- **当前判断**：不把 Windows OCR 直接加入无依赖 MCP server。下一步对比一个 package-identity helper、按需启动的本地 Tesseract 适配、Screenpipe accessibility/OCR 输出三条方案；优先满足按需处理、中文能力、低常驻占用、无截图历史留存。

## 持续视觉输入与 Dot 实时语音

调查更新：2026-12-12；本节只记录 OpenAI 公开支持面，语音回合是否接收异步事件仍须本机实测。

| 路线 | 官方确认 | 与“当前通话实时共享”的差距 |
|---|---|---|
| ChatGPT Voice Live + 手动图片 | Live 语音可在同一 chat 接收用户手动添加的文字和图片，并继续语音回应。 | 这是用户添加单张图片，不是本地程序持续推帧。官方没有说明 Dot 进行中的电话能否由 Appshot 快捷键把图像加入正在通话的同一上下文。 |
| Windows Appshots | Windows 桌面支持双 Alt 截取前台应用窗口，也可设为 Current chat；连续 appshots 会添加到同一 chat，并作为附件存入本地 session file。 | 一次热键对应一次附件。官方文档没有说明它会被活跃 Dot 语音回合读取，更没有描述自动连续采集。适合作为验证“单张图能否进入当前通话”的低成本实验，不等于共享视频流。 |
| Windows Computer Use | 官方支持 Work/Codex 在 Windows 查看和操作前台 GUI；Dot 可在已连接电脑上启动本机 Work/Codex 任务，Voice 可协调独立任务并把进度和结果带回语音对话。 | 这是任务主动观察/操作桌面，不是持续视频帧流。需实测能否在 Dot 通话不中断时运行一个有时限、只读观察的本机任务，并把屏幕变化及时播报回该通话。 |
| MCP 工具 | ChatGPT 通过模型选工具、服务端返回结果、模型继续对话。用户已经报告 `capture_screen` 和 `list_monitors` 测试通过；其中截图是按需单张调用。 | 工具被调用才采图，不能自行将下一帧送入通话。工具结果返回同一 Dot 通话只证明回合内工具联动，不证明持续视觉输入。 |
| MCP Events | 官方支持 Dot 订阅 MCP 事件；事件经已签名 webhook 送到订阅 chat，ChatGPT 异步处理并按指令响应。 | 需要 Streamable HTTP 或 MCP 2.0 HTTP、持久化订阅和可访问的 HTTPS 回调，不适配当前本机 stdio 插件。官方未承诺事件进入正在进行的语音回合，也未定义图像输入格式；事件 body 上限 256 KiB。可先用于合成文本事件验证异步通知，不应作为实时图像流。 |
| Realtime API | Realtime API 支持语音输入/输出与图像输入。当前 `gpt-realtime-2.1` 模态说明标为 image input、video unsupported。 | 需要自行管理 API 会话/客户端；不会自动继承 Dot 的身份、记忆、原生语音和既有工具体系，并有 API 费用，不符合优先目标。 |

### 当前可行性判断

**官方确认**：Windows ChatGPT Desktop 有按键触发的单次 Appshot，并可指定 Current chat；Voice 可把独立任务的进度、阻塞项和结果带回语音对话；Dot 支持 MCP Events，事件送达订阅 chat 后异步处理；Realtime API 可在语音 session 内接收 image input。

**尚未知**：Windows Computer Use 本机任务能否在进行中的 Dot 通话期间持续观察并及时回报屏幕变化；MCP Events 到达时 Dot 是否会在当前通话内语音回应；事件之后调用本机 MCP 截图是否把图像交给同一语音回合。用户提交的 Appshot 截图显示“无法附加应用快照”，且用户已明确不采用该单张附件路线。

**技术推断**：MCP Events 可能实现“屏幕变化通知 → Dot 收到提示 → 再调用本机截图工具”，但现有文档只保证异步事件处理，不保证回到活跃语音通话；每次截图仍是单张图，不能称为视频流或已证明的实时共享。先用无屏幕数据的合成文本事件验证 Dot 的事件送达与语音行为，再决定是否接本机视觉 watcher。

### 推荐的验证顺序

1. 保持 Mint 的 Dot 语音通话，要求 Dot 启动一个在已连接 Windows 电脑上运行的本机 Work/Codex Computer Use 任务，限定 30 秒、只观察不点击/输入/更改内容，并在同一语音对话中报告屏幕变化。
2. 使用无敏感窗口和不提前告知 Dot 的可见测试内容。记录本机任务是否启动、是否出现权限确认、语音通话是否持续、变化是否被及时观察与语音播报、延迟和任务结果落点。
3. 区分“任务完成后总结”和“观察期间的及时播报”。只有后者多轮成功，才将 Computer Use 视为实时联动候选；这仍不等于原始连续视频流。
4. 若 Computer Use 只在任务结束后返回结果，再用 MCP Events 的合成文本事件验证能否推送状态到 Dot；它需要 HTTP plugin、持久化订阅和 HTTPS webhook，官方只保证异步送达订阅 chat。
5. 若事件只到达 chat/Activity 或独立任务，就把它限定为异步提醒。只有结果能回到活跃语音回合后，才测能否继续调用本机 MCP 截图工具。
6. 只有上述链路通过后，才实现本机可见开关的低频变化 watcher。先测试窗口变化通知，再单独评估图像；若无法及时反馈到同一语音通话，就不称作实时屏幕共享。

公开文档：

- [ChatGPT Voice：Live 图像输入与 iOS/Android 屏幕共享范围](https://help.openai.com/en/articles/20001274-chatgpt-voice)
- [Windows/macOS Appshots](https://learn.chatgpt.com/docs/appshots)
- [ChatGPT Voice Desktop 与 Appshot context](https://learn.chatgpt.com/docs/features/voice)
- [Dot messaging and calls](https://learn.chatgpt.com/docs/dots/channels)
- [ChatGPT desktop changelog](https://learn.chatgpt.com/docs/changelog?type=chatgpt-desktop-app)
- [Computer Use on Windows](https://learn.chatgpt.com/docs/computer-use)
- [MCP Events](https://developers.openai.com/plugins/build/mcp-events)
- [Realtime API conversation guide](https://developers.openai.com/api/docs/guides/realtime-conversations)
- [gpt-realtime-2.1 modalities](https://developers.openai.com/api/docs/models/gpt-realtime-2.1)

## 一手来源

- [Getting started with your dot](https://help.openai.com/en/articles/20001530-getting-started-with-your-dot)
- [Meet dots](https://learn.chatgpt.com/docs/dots)
- [Connect computers and apps to your dot](https://learn.chatgpt.com/docs/dots/computers-and-apps)
- [ChatGPT Voice](https://help.openai.com/en/articles/20001274-chatgpt-voice)
- [ChatGPT Work and Codex](https://help.openai.com/en/articles/20001275-chatgpt-work-and-codex)
- [Skills in ChatGPT](https://help.openai.com/en/articles/20001066-skills-in-chatgpt)
- [Plugins in ChatGPT](https://help.openai.com/en/articles/20001256-plugins-in-chatgpt)
- [Connecting custom MCP servers in ChatGPT](https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt)
- [Package your plugin](https://developers.openai.com/plugins/build/plugins)
- [Desktop-only plugins](https://developers.openai.com/plugins/deploy/desktop-only)
- [Screenpipe repository](https://github.com/screenpipe/screenpipe)
- [Screenpipe MCP package README](https://github.com/screenpipe/screenpipe/tree/main/packages/screenpipe-mcp)
- [Screenpipe REST API reference](https://docs.screenpi.pe/cli-reference)
- [Microsoft Windows.Media.Ocr](https://learn.microsoft.com/en-us/uwp/api/windows.media.ocr)
- [Microsoft OcrEngine](https://learn.microsoft.com/en-us/uwp/api/windows.media.ocr.ocrengine)
- [PyWinRT installation](https://pywinrt.readthedocs.io/en/latest/installing/)

