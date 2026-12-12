# Dot voice and Local Skills integration

## Verified path

1. The user enables local computer access for Dot in the ChatGPT desktop app.
2. Dot starts a local Work or Codex task on that connected computer.
3. The local task can use the installed `mint-vision` skill and invoke the Python CLI.
4. The task can inspect CLI output and, if its host provides local image reading, open the returned PNG path.
5. Dot can continue coordinating the task and conversation.

## Not verified or not documented

- The live voice session does not expose a public Local Skill callback for a running Python process.
- The CLI cannot push image bytes into a voice turn, wake Dot on a queue event, or ask Dot to speak.
- A screenshot path is not equivalent to an image attached to the model's visual context.
- Continuous queue polling by Dot has not been demonstrated in this release.

The watcher therefore provides local buffering and polling only. It does not claim Modes C/D (continuous visual injection or action feedback) as complete. The next research step is a real Dot Windows session that confirms skill discovery, local task lifecycle, and the host's local-image reading behavior. Voice-stream injection remains blocked until OpenAI exposes a supported interface or the product itself supplies one.

The earlier repository history includes a separate local-MCP experiment. That experiment is outside this Local Skills-only implementation and is not treated as proof that a Local Skill can inject results into a voice call.
