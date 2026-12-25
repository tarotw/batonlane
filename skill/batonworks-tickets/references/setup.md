# Setup and connection problems

**Login.** Run this and give the user the link and the code it prints. You may run it yourself, because no
secret appears in the conversation:

```
python3 ~/.agents/skills/batonworks-tickets/scripts/batonworks.py login --url https://batonworks.example.com
```

The user signs in with their company account, compares the code, and confirms. If your tool stops the command
before that, run the same command again after they confirmed. The connection lasts 90 days by default.

If the server has no company sign-in, the command asks for a token instead. Then the user must run it in their own
terminal, so the token does not enter the conversation. They get it from the Batonworks administrator. On a machine where
agents run, use a token with only the `work` scope.

**Codex cannot reach the server.** Its sandbox blocks network access by default. The user can allow just
the Batonworks server in `~/.codex/config.toml`. A `sandbox_mode` setting overrides this, so remove it:

```toml
default_permissions = "batonworks"

[features]
network_proxy = true

[permissions.batonworks.filesystem]
":root" = "read"
"~/.batonworks" = "write"

[permissions.batonworks.filesystem.":workspace_roots"]
"." = "write"

[permissions.batonworks.network]
enabled = true
allow_local_binding = true   # needed when the name resolves to a private address

[permissions.batonworks.network.domains]
"batonworks.example.com" = "allow"
```

If every sandboxed command fails with `bwrap: ... Operation not permitted`, the sandbox itself cannot start.
Some Linux systems (Ubuntu 24.04 among them) restrict the user namespaces it needs. Codex may then ask to run
commands outside the sandbox. That is for the user or their administrator to fix, not for you to work around.

Use a DNS name, not `localhost` or a private IP address: those skip the sandbox's proxy and stay blocked.

**Claude Code asks before every command.** The user can allow this one script in `~/.claude/settings.json`.
Rules are compared as text, so list the path in both forms, with the user's own home folder in the second:

```json
{"permissions": {"allow": [
  "Bash(python3 ~/.claude/skills/batonworks-tickets/scripts/batonworks.py *)",
  "Bash(python3 /home/alice/.claude/skills/batonworks-tickets/scripts/batonworks.py *)"
]}}
```

If it still asks, run the script as a single command, without `&&`, `;` or `cd` in front.

**Certificate errors.** For a company CA, set `SSL_CERT_FILE` to its bundle. Never turn verification off.
