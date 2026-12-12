# Phase 0 测试记录

**截至 2026-12-12：用户确认 Phase 0 测试轮已结束。** 可追溯记录确认 Dot 通话中的 `ping` 连续性：用户确认通话未中断，15:56:42 的新验证码与成功日志匹配。用户随后报告 `capture_screen` 与 `list_monitors` 已测试，并指出截图工具只是按需截取，区别于实时共享；具体客户端/语音模式、图像答案准确度和延迟未提供，因此只记录为用户报告的工具测试，不推断持续视觉输入已通过。本机 `mint-vision-phase0@mint-vision-local` 0.1.0 曾安装。

## 开发机快速验证

2026-12-12 在本机 Windows Python 3.12.7 上执行：

- `py -3 -m py_compile src/mint_vision_server.py`：通过。
- 以 MCP stdio JSON-RPC 发送 `initialize`、`tools/list`、`ping`、`get_time`、`get_active_window`：服务器完成握手并列出全部五个工具；`ping`、本地时间和前台窗口均返回成功。本次前台窗口实际返回 `ChatGPT` / `ChatGPT.exe`。
- 新 MCP 进程连续调用两次 `ping`：收到两个不同随机码，二者均存在本地 JSONL 调用日志。日志里没有窗口标题字段。
- 对 2×1 合成 BGRA 像素运行 PNG 编码并解码：签名、尺寸、RGB 通道顺序和 zlib 数据均通过。
- MCP server 内部耗时日志：`ping` 0.02–0.03 ms、`get_time` 0.01 ms、`get_active_window` 0.93 ms（仅本机函数耗时，不含模型/客户端/语音往返）。
- 安装后通过当前 ChatGPT Desktop host 调用一次 `ping`：返回新随机码，且该码与安装缓存目录中的 JSONL 日志匹配；结果为 `ok`，本次 server 耗时 0.06 ms。这确认插件启动和本地 MCP 调用，但不代表 Dot 语音可用。
- 15:54:32 又观察到一条安装缓存中的成功 `ping`：用户发来的 `FE0CEA5AD678` 与日志中的随机码完全匹配，结果为 `ok`。它确认本机工具确实被调用；当时的交互入口（Dot 语音或文本）未记录，因此不据此判断语音连续性。
- 15:56:42 再次观察到成功 `ping`：用户发来的 `48C398882E7A` 与日志完全匹配，结果为 `ok`。用户同时确认语音通话没有中断，故记录为 Dot 通话期间本机工具调用与会话连续性通过。

上述 `ping` 是 ChatGPT Desktop host 的实际 MCP 工具调用；用户确认最后一次调用发生在 Dot 通话中且通话未中断。当前这份实验记录没有真实 `capture_screen`、`open_notepad`、Work/Codex 调用或响应时长数据。用户后续确认测试轮结束，但没有给出这些条目的逐项结果。

## 实验记录表

每一轮复制一份填写，并将准确时间与 `logs/phase0-calls-YYYYMMDD.jsonl` 行关联。响应延迟应记录“用户说完/发送到 Dot 首次返回工具结果或语音回应”的实测时间；如果不方便精确计时，写估算方法。

| 字段 | 记录 |
|---|---|
| 实验 ID / 日期时间 | |
| 客户端与版本 / 当前体验（Chat、Work、Codex、Dot call） | ChatGPT Windows `26.1209.2770.0`（本次观察；复测时重新确认） |
| MCP 插件安装及工具状态 | |
| Dot 的本机访问 Allow 状态 | |
| 请求原文 / 是否语音或键入 | |
| 预期工具 / 本地日志 request_id 与随机码 | |
| 实际调用、返回值与答案准确度 | |
| 响应延迟（ms） | |
| 麦克风/屏幕录制/辅助功能权限提示 | |
| 通话是否断开、暂停或另开任务 | |
| 备注 / 截图是否在同一会话可见 | |

## 执行步骤

### A. Desktop 普通本机文本会话

1. 在 ChatGPT Desktop 打开 `D:\1\Mint-Vision`，信任本地仓库（如提示），关闭并重新打开应用。
2. 在 Plugins > `Mint Vision (local test)` 中安装/启用 Mint Vision。确认工具列表显示当前插件版本的工具。
3. 在 ChatGPT Desktop 本机 Chat 线程请求：“Call Mint Vision ping once. Tell me the code exactly.”
4. 确认返回码和本地 JSONL 一致，并在下一次调用确认码变化。
5. 依次询问当前活动窗口和当前屏幕；先检查图像确实出现在结果里，再问 Notepad。记录错误和耗时。

### B. Work 与 Codex 本机线程

分别在 **Work Local** 与 **Codex local** 新建本机线程，重复 A 的 `ping`、活动窗口和截图测试。不要把云 Work/Codex 环境当作本机 MCP 测试。确认允许本机任务的账号/工作区设置；不修改工作区策略。

### C. Dot 实时语音（核心门槛）

1. 在 ChatGPT Desktop 中打开 Mint 的 Dot profile > Computers，确认本机显示在线；如未连接，按 UI 的 Allow access 明示授权。记录状态，不用代码改客户端状态。
2. 确认本机插件已安装，且工具在本机 Desktop 线程可用。开始一段全新的 Dot 通话，保持通话界面打开。
3. 语音说：“薄荷，你调用本地 ping 工具，告诉我这次新生成的验证码。”
4. 核对：是否在本地 JSONL 新增 ping、随机码是否为本次文件中的新值、Dot 是否通过当前通话用语音回答、通话是否仍在同一会话。
5. 再说：“薄荷，你看看我现在打开了什么窗口？”核对前台窗口 title，并确认没有仅凭历史猜测。
6. 通过以上后才请求看一次屏幕。核对图像或图像相关结论是否回到同一 voice thread；记录实际截图尺寸、视觉准确性、延迟和通话连续性。
7. 最后单独明确请求打开记事本；观察用户确认提示/工具调用；随后请求一次新截图，确认工具结果能看见操作后的新窗口。

### D. 任务结果回传

保持一段 Dot 通话时要求它启动一个可识别的 Work/Codex 轻量任务（如只读取时间并写出短结果），同时继续说话。记录任务是否另开 task/thread、回传是否在原通话中出现、是否由 Dot 主动播报，以及结束通话对任务的影响。该项不等同于 MCP 同一回合调用。

**2026-12-12 现场结果。** 本轮语音指令要求启动一个本机 Codex 任务，等待 10 秒后调用一次 `ping`，完成后在原通话里播报结果。本机 `logs/phase0-calls-20261212.jsonl` 在 20:48:37（UTC+8）记录一次成功的 `ping`，返回码 `46045BB1CA49` 与用户提供的码一致。用户确认薄荷在原通话里主动念码，期间没有追问，并随后确认界面里出现了新任务。独立任务启动和原通话播报已现场观察到；本机日志未记录任务 ID，实际等待时间、端到端延迟以及图像回传仍待测。

**单张截图的任务回传。** 20:53:36（UTC+8），已安装版本 `0.2.1` 的本机日志记录成功执行 `capture_screen`，目标为 `active_window`，图像为 1920×1039 PNG，本机工具耗时 188.28 ms。该试验的语音指令要求启动本机 Codex 任务。用户确认薄荷准确主动读出了记事本中新写的文字，截图也出现在原对话中。它记录为任务结果回传。当前 Dot 对话直接调用截图的语音结果仍需单独测量。

**路线澄清。** 新 Codex 任务测试了异步任务结果回传，属于独立的 B 路线。它不是本机工具或 Local Skill 直接调用的前提。后续两张变化截图的实验改为让薄荷在当前本机 Dot 对话里直接调用 Mint Vision。版本 `0.3.2` 的插件列表显示已启用，安装缓存中的工具定义与源码一致；`codex plugin add` 同时报告旧缓存备份权限错误，版本列表和文件哈希检查仍显示 `0.3.2` 已在缓存。

## 验收判定

- **通话工具调用通过**：新 `ping` 对应本地日志 + 返回随机码准确 + Dot 当前通话语音反馈 + 通话未结束/重开。
- **视觉通过**：`capture_screen` 实际调用，工具结果含图像，Dot 能描述画面中现场可核对信息，并在同一通话中持续交流。
- **操作回环通过**：明确请求后启动 Notepad，回到同一语音会话可见新前台窗口/截图，并获得结果反馈。
- 若只有文本调用成功或异步任务完成，记录为部分结果；不能判定语音与视觉并行通过。
- 每个场景最好重复 3 次，以排除工具误选、缓存和短暂网络故障。每轮均应有新 ping code。

## 当前已完成/未完成

- **已完成**：本机包版本只读观察；源码、manifest、skill、日志字段和实验流程搭建。
- **已完成**：用 `codex plugin marketplace add D:\1\Mint-Vision` 注册本地 marketplace，再用 `codex plugin add mint-vision-phase0@mint-vision-local` 安装。CLI 显示 `installed: true`、`enabled: true`；缓存目录为 `D:\CodexData\plugins\cache\mint-vision-local\mint-vision-phase0\0.1.0`；当前 host 可调用 `ping`。
- **已完成（用户确认）**：Phase 0 本轮测试结束。
- **已记录验收**：Dot 通话期间 `ping` 新码与本地日志匹配，通话未中断。
- **证据尚未逐项整理**：活动窗口、真实截图、Notepad 操作、Work/Codex 回传和 Screenpipe 资源/过滤；不把这些写成已通过。

## Phase 1 基础实现记录（0.2.1）

- 已实现但未在 Desktop MCP host 验证：显示器枚举、全桌面/单显示器/前台窗口截图选择、显式调用的屏幕变化对比。
- **本地安装**：2026-12-12 执行 `codex plugin add mint-vision-phase0@mint-vision-local --json`，返回版本 `0.2.0`、路径 `D:\CodexData\plugins\cache\mint-vision-local\mint-vision-phase0\0.2.0`；随后 `codex plugin list --marketplace mint-vision-local --json` 显示 installed/enabled 均为 true。
- **当时安装**：同日更新到 `0.2.1`；CLI 返回路径 `D:\CodexData\plugins\cache\mint-vision-local\mint-vision-phase0\0.2.1`，插件状态为 installed/enabled。安装时只验证打包与安装状态。后续单张图像实测见上文。
- **用户报告的实测**：`capture_screen`、`list_monitors` 已测试。用户确认截图为按需调用；测试是否处于 Dot 实时通话、图像识别结果和往返延迟未说明。
- **尚无记录**：`check_screen_change` 的首次基线、第二次比较、显示器边界、多显示器坐标及变化误报情况。
- 屏幕变化比较在 server 进程内保留 32×18 RGB 特征样本；首调建立基线，不表示屏幕未发生变化。
- OCR 尚未实现。Windows OCR API 有 MSIX package identity 限制，具体结论及候选方案见 [research.md](research.md#ocr-provider-check)。
- 下一次现场实验按 [event-probe.md](event-probe.md) 执行：经 Secure MCP Tunnel 接入独立 `test.event` 探针，在活跃语音中订阅，再从外部 PowerShell 触发随机码。用户已拒绝单张 Appshot 路线。

### MCP Events probe implementation (2026-12-12)

- Added `src/mint_vision_event_probe.py`, a separate server that advertises only synthetic `test.event` and `event_probe_status`; it has no screen capture or computer-control tools.
- `scripts/event-probe-smoke.ps1` passed local checks for MCP event discovery, Standard Webhooks signatures, unsafe callback URL rejection, DPAPI-encrypted subscription persistence, callback challenge handling, subscribe/unsubscribe, and probe status.
- Downloaded the official OpenAI `tunnel-client` v0.0.23 Windows amd64 release. SHA-256 matched the release `SHA256SUMS.txt`; the binary bundle is installed under `%LOCALAPPDATA%\MintVision\tools\tunnel-client\v0.0.23`.
- At this point the authenticated OpenAI tunnel, ChatGPT plugin discovery, webhook delivery, and Dot live-call response were **not yet tested**. Later runtime logs record successful tunnel metadata retrieval; connector and voice delivery are still unverified.

### Tunnel startup attempt and local correction (2026-12-12)

- User-pasted logs from approximately 20:00–20:03 +08 show `tunnel-client doctor` passing static profile checks, then `tunnel-client run` receiving repeated HTTP 401 `invalid_api_key` responses. No authenticated tunnel session or event delivery was established.
- The same logs show the configured Windows stdio command being parsed with its backslashes removed, so Python repeatedly failed to open the MCP server file. This was a local command-format bug, not a successful MCP launch.
- Corrected `scripts/run-event-probe.ps1` to give tunnel-client a forward-slash path and to accept pasted runtime keys through a hidden secure prompt. Updated the current user's tunnel profile at `%APPDATA%\tunnel-client\mint-vision-event-probe.yaml` to use `D:/1/Mint-Vision/src/mint_vision_event_probe.py`.
- Added a one-shot read-only tunnel metadata lookup before `run`, using the same runtime key and suppressing any ambient admin key, so an invalid key exits before the long-running poller can retry. The lookup validates key acceptance and Tunnel Read access; Tunnel Use still requires the actual runtime connection.
- After correction: PowerShell parsing, Python syntax, `event-probe-smoke.ps1`, tunnel-client static `doctor`, and direct MCP stdio `initialize` / `events/list` / `tools/list` checks all passed.
- Still unverified at this stage: connector discovery, event callback delivery, and whether Dot speaks an event during the same active voice call. The runtime logs supplied later record tunnel metadata retrieval and poller startup.

### Tunnel authenticated and ready (2026-12-12 20:18 +08)

- User-pasted runtime logs show tunnel metadata successfully fetched and the control-plane poller started, with no 401 response in the supplied excerpt.
- A local read-only check returned `/readyz = ready`; the tunnel-client and Python probe child processes were running.
- `/health/mcp` reported `status: unknown`, `state: not_observed`, `initialize_epoch: 0`, and no `tools/list` result. This means the local bridge is up, but no ChatGPT MCP initialization/tool-discovery request had been observed at the time of inspection.
- Event subscription, callback delivery, and Dot voice response remain untested.

### Desktop STDIO tool discovery (2026-12-12)

- The user saved the direct STDIO entry in ChatGPT Desktop. The current Codex desktop session discovered `event_probe_status` and received `{"event":"test.event","active_subscriptions":0}`. This confirms the local tool responds through that entry without using the Tunnel for the tool call.
- The official [MCP Events guide](https://developers.openai.com/plugins/build/mcp-events) lists HTTP transports for event subscriptions. Dot event discovery, a real subscription, and delivery into the active call still require separate evidence.
- During the Dot voice trial, the user reported that Mint could not subscribe to `test.event`. A subsequent status call still returned `active_subscriptions: 0`; the local probe has no request trace that establishes whether `events/subscribe` was attempted. No event was emitted in this trial, so voice delivery remains untested.
- The Tunnel still showed `not_observed` for MCP discovery. It had not been connected from the ChatGPT side in this trial. The [ChatGPT connection guide](https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt) documents the web custom MCP setup for eligible Business and Enterprise/Edu workspaces. Check eligibility before proceeding with that route.

### Appshot 失败记录（2026-12-12）

- 用户提供的截图中出现三条“无法附加应用快照”错误提示；未附加成功。
- 用户明确表示不采用单张 Appshot 路线；后续只记录为已排除的附件分支，不再继续排障。

### 本机 Dot 对话直接观察两次变化（0.3.2，待测）

本机已验证 MCP 工具发现及空闲状态。用合成像素和模拟控制窗口验证了同意前不采样、同意后检测两次变化、失去焦点就停止。`0.3.1` 已安装，安装缓存中的运行文件与源码一致。`0.3.2` 把调用说明调整为当前 Dot 对话直接使用本机工具，尚无实际通话结果。

1. 在当前本机 Dot 语音对话中，直接请薄荷使用 Mint Vision 调用 `start_window_watch`，随后用 `next_window_change` 等待并逐次读图。
2. 在 Windows 控制面板点击 **Start watching**，五秒内切到一个空白测试记事本。等面板显示 **Watching Notepad**，粘贴一行新文字并留在该窗口。
3. 听到第一次回报后，在记事本另起一行粘贴第二句。若约 20 秒还没听到第一次回报，也可输入第二句，记录两次是否只在任务结束后一次返回。
4. 记录两张图的出现位置、两次播报是否准确、第一张是否在第二次变化前回传，以及从各次编辑到播报的延迟。通过后再扩展到更多窗口或更长时间。
5. 结束通话或中途取消时，点面板 **Stop** 或直接关闭面板。观察还会在记事本失焦、两张截图生成或到达 75 秒时停止。
