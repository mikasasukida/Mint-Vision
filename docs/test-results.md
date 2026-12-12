# Acceptance record

Status as of 2026-12-12: implementation package assembled; host acceptance is pending.

| Test | Result | Evidence needed |
| --- | --- | --- |
| 01 — Skill discovery and `ping` | Not run | Dot on connected Windows computer invokes `mint-vision`; CLI returns a request ID. |
| 02 — Local task during a Dot call | Not run | Confirm the local task starts while a call is active and Dot reads the response. |
| 03 — Delayed local task result | Not run | Confirm Dot can continue the specific local task and surface its result. |
| 04 — Screenshot image reading | Not run | Confirm the Dot local task can visually inspect a returned PNG, not just its path. |
| 05 — Repeated window observation | Not run | Confirm watcher events arrive via polling and repeated screenshots are read in one task. |
| 06 — Native action loop | Not run | Confirm Dot native local controls perform an explicitly requested action and can re-read the result. |
| 07 — Voice plus sustained observation | Not run | Requires a supported voice/session callback; current public Local Skills docs do not define one. |

No Windows runtime smoke test has been run as part of this package build. Manifest and archive validation are recorded separately in the task handoff.
