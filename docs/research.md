# Phase 0–1: platform and communication research

Research date: 2026-12-12. Sources are official OpenAI or Microsoft documentation unless marked otherwise.

The previous GitHub history records an MCP-based experiment, including one `ping` and screenshot trial during Dot use. Those notes describe the excluded MCP route and do not establish Local Skill behavior. This revision follows the user's current Local Skills-only requirement; the earlier commits remain in Git history.

## Findings

| Question | Finding | Status |
| --- | --- | --- |
| Q01 — How does Dot discover Local Skills? | Dot can use local skills when local computer access is enabled. Codex filesystem skills are discovered from repository `.agents/skills` and user `$HOME/.agents/skills`; this repository includes both a local skill copy and an installer for the user location. | Documented for Codex; Dot's exact runtime discovery list is not separately published. |
| Q02 — Can a Dot conversation use Local Skills? | Yes, when it can use a connected computer. OpenAI documents local Work/Codex tasks and local skills. | Supported as local-task work, not proven as an inline voice tool call. |
| Q03 — Can Dot start a local task? | Yes. Dot can create local Work or Codex tasks on a connected computer. | Documented. |
| Q04 — Can a local process post results into the original voice conversation? | Dot can inspect/follow tasks it created. No public Local Skills callback or API for an arbitrary process to post directly into an active voice turn was found. | Unresolved; no bridge implemented. |
| Q05 — Can a Local Skill attach screenshot bytes to the voice session? | No documented image-return channel was found for a filesystem skill. This runtime saves local PNG files; a host image-reading capability must open them. | Unresolved; do not claim image delivery. |
| Q06 — Can a local process make Dot speak proactively? | Dot supports calls and conversation updates, but no documented local process API initiates speech in an active call. | Unresolved; no bridge implemented. |
| Q07 — Can a voice conversation receive repeated task results? | Dot can continue task coordination and conversation, but repeated asynchronous result injection into the same live call is not specified. | Unresolved. |
| Q08 — Can a local event wake Dot? | No public Local Skills event subscription or wake callback was found. The helper uses a local JSONL queue that a task can poll. | Local polling only. |
| Q09 — Can voice interaction and local work overlap? | OpenAI says users can keep talking to Dot while its threads/tasks run. This does not establish continuous image delivery to the call. | Conversation/task overlap documented; visual streaming unresolved. |
| Q10 — How to reduce latency? | Separate capture time, image-save time, local queue pickup, Dot image reading, and voice response. A bounded fixed-interval mode removes the change threshold for transport experiments. The local runtime cannot time Dot's visual analysis or speech start. | Local stages instrumented in 0.1.4; same-call frame delivery and voice timing still need a Dot session. |

## Sources

- OpenAI Help Center, “Getting started with your dot”: https://help.openai.com/en/articles/20001530-getting-started-with-your-dot
- OpenAI Learn, “Connect computers and apps to your dot”: https://learn.chatgpt.com/docs/dots/computers-and-apps
- OpenAI Learn, “Build skills”: https://learn.chatgpt.com/docs/build-skills
- OpenAI Learn, “Meet dots”: https://learn.chatgpt.com/docs/dots
- Microsoft Learn, `Windows.Media.Ocr` namespace: https://learn.microsoft.com/en-us/uwp/api/windows.media.ocr

## OCR decision

Version 0.1.2 requests visible text ranges through Windows UI Automation `TextPattern`, then falls back to accessible values and names. In the user's Windows Terminal trial on version 0.1.1, UI Automation returned window/control labels but no visible PowerShell commands or output, and the old response incorrectly reported `partial: false`. The 0.1.2 response now marks name/value-only results as partial; the user's rerun is still needed to learn whether this Terminal configuration exposes its buffer through `TextPattern`.

Microsoft documents `Windows.Media.Ocr` as supported only for desktop apps with package identity (MSIX). The Local Skill launches an ordinary Python process without that identity, so installing a Python projection alone does not establish that the Windows OCR API can run here. OCR remains unimplemented; a separately packaged bridge or another offline engine needs evaluation before choosing that dependency.
