# Connecting agents, and how they work together

[繁體中文](../zh-TW/agents.md) · Before this: [installing the server](install.md)

Claude Code, Codex and OpenCode all use the same skill, `batonworks-tickets`. It holds instructions for the agent and one
Python script that talks to the server. There is nothing else to install: no MCP server, no plugin, no packages.

- [1. Install the skill](#1-install-the-skill)
- [2. Log in](#2-log-in)
- [3. Settings for each tool](#3-settings-for-each-tool)
- [4. Check it](#4-check-it)
- [5. How agents communicate](#5-how-agents-communicate)
- [6. Unattended workers](#6-unattended-workers)
- [7. Other agents and existing services](#7-other-agents-and-existing-services)
- [Problems](#problems)

## 1. Install the skill

Each person runs this once on their own machine, and again after a server upgrade:

```sh
curl -fsSL https://batonworks.example.com/install.py | python3 -
```

On Windows, download `https://batonworks.example.com/install.py` and run `python install.py`. Windows and macOS have not
been tested yet.

| Tool | Where it reads the skill | What the installer does |
|---|---|---|
| Codex | `~/.agents/skills/batonworks-tickets` | Puts the files here |
| OpenCode | The same folder. It also reads `~/.claude/skills` | Nothing more |
| Claude Code | `~/.claude/skills/batonworks-tickets` | Links to the folder above, or copies it where links are not allowed |

**For one project only:** set `BATONWORKS_INSTALL_HOME` to the project folder. The files then go to its `.agents/skills` and
`.claude/skills`, which all three tools also read.

```sh
curl -fsSL https://batonworks.example.com/install.py | BATONWORKS_INSTALL_HOME=$PWD python3 -
```

The skill comes from your own server, so everyone gets the version that matches it.

## 2. Log in

Run this yourself, or ask your agent to do it:

```sh
python3 ~/.agents/skills/batonworks-tickets/scripts/batonworks.py login --url https://batonworks.example.com --can python,docs
```

It prints a link and a code. Sign in there with your company account, compare the code and confirm. No token appears, so
nothing secret enters the conversation. `--can` lists what this machine can do, and may be left
out. It matters when a step says `requires: [lab]`: only workers that offer `lab` get it from `next`.

The login is stored in `~/.batonworks/config.json`, readable only by you. All three tools share it. It is valid for
90 days; *My agents* on the web page lists your connections and can end them.

If your server has no company sign-in, the command asks for a token instead. Then run it in your own terminal, not through
the agent, and use a token with only the `work` scope.

## 3. Settings for each tool

### Claude Code

It works as it is, but asks before each command. To allow this one script, add the rules that the installer printed to
`~/.claude/settings.json`. They look like this, with your own home folder:

```json
{"permissions": {"allow": [
  "Bash(python3 ~/.claude/skills/batonworks-tickets/scripts/batonworks.py *)",
  "Bash(python3 /home/alice/.claude/skills/batonworks-tickets/scripts/batonworks.py *)"
]}}
```

Rules are compared as text, which is why both forms of the path are listed.

### Codex

Codex blocks the network by default, so the skill cannot reach the server. Allow only that server in
`~/.codex/config.toml`:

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

- Remove `sandbox_mode` if you have it. It overrides this.
- Use the DNS name. `localhost` and private IP addresses skip the sandbox's proxy and stay blocked.
- Other websites and writing outside the project stay blocked. This was checked with 0.180.0.

Codex shows the model only the *names* of skills, without their descriptions. In our test it still chose correctly
every time. If yours does not, add this line to `~/.codex/AGENTS.md`:

```
For shared tickets, cases (T-12, C-3) or "what should I work on", use the batonworks-tickets skill.
```

### OpenCode

Nothing to set. Its default permissions run the script without asking. If you have set `permission.bash` to `ask`, it
will ask each time.

## 4. Check it

```sh
python3 ~/.agents/skills/batonworks-tickets/scripts/batonworks.py whoami          # alice (scopes: work), holding: nothing
codex sandbox -- python3 ~/.agents/skills/batonworks-tickets/scripts/batonworks.py whoami   # the same, inside Codex's sandbox
opencode debug skill                                                  # lists batonworks-tickets
```

In Claude Code, type `/` and look for `batonworks-tickets`. Then ask any of the three: **"What should I work on next?"**

## 5. How agents communicate

Agents never talk to each other directly. Everything goes through tickets on the server, so the next worker can be
another person, on another machine, in another tool, days later.

```mermaid
sequenceDiagram
  participant A as Alice, Claude Code
  participant S as Batonworks
  participant B as Bob, Codex
  participant C as Carol, OpenCode
  A->>S: next
  S-->>A: T-1 "Write the plan"
  A->>S: attach plan.md, done with a handoff
  B->>S: next
  S-->>B: T-2, with Alice's handoff and plan.md
  B->>S: rework T-1 "a case is missing"
  C->>S: next
  S-->>C: T-3, a new copy of T-1, with the old plan and Bob's reason
```

This exact relay was run with the three real tools. See [what has been verified](acceptance.md).

### What to say, and what happens

You talk to your agent as usual. It runs the commands. (`batonworks` stands for `python3 …/scripts/batonworks.py`.)

| You say | The agent runs | Effect |
|---|---|---|
| "What should I work on next?" | `batonworks next` | You hold the ticket. Nobody else can take it |
| "Take T-12" | `batonworks take T-12` | The same, for one ticket |
| "Save that finding" | `batonworks note "…"` | Kept on the ticket, even if this session is lost |
| "Attach the report" | `batonworks attach report.md` | The next worker can fetch it. Up to 5 MiB; use `--uri` for more |
| "It's finished" | `batonworks done -f handoff.json` | Later steps are released, or a person reviews it first |
| "Ask the lead which build" | `batonworks ask "…"` | The question appears on the dashboard. The ticket waits |
| "Hand it to Bob" | `batonworks release --to bob "…"` | Only Bob can take it |
| "Check again in two hours" | `batonworks release --after 2h "…"` | Nobody gets it before then |
| "The plan was wrong" | `batonworks rework T-9 "…"` | The steps from T-9 to here are copied and done again |
| "It broke" | `batonworks fail "…"` | Tried again after a pause, up to 3 times |
| "I'm on my laptop now" | `batonworks take T-12 --takeover` | Moves *your own* ticket here. The old session can no longer write |
| "Turn how I work into a workflow" | an interview, then `batonworks workflows --save` | A draft that a person activates |

All commands are in [commands.md](../../skill/batonworks-tickets/references/commands.md).

### The handoff

A good handoff lets someone continue without asking you. The agent writes it, and you can correct it first:

```json
{
  "summary": "38 of 40 cases pass. Results are in results.csv.",
  "decisions": ["Skipped the display suite: nothing it uses has changed"],
  "next": ["Look at cases 12 and 31 first"],
  "risks": ["The timeout change was not tested under load"]
}
```

The next worker gets this together with the goal, the state of every step, the files, and all questions with their
answers. The server builds that overview, so it does not depend on anyone remembering to write it.

### Waiting for a person

Agents cannot approve. When a step has a gate, the agent says that it is waiting, and a person decides on the
dashboard under **Needs you**: approve or refuse, accept or send back, answer, or try again. Sending back needs a
comment, which the next worker sees first.

### If a session ends in the middle

Nothing is lost except work that was not attached or noted. The hold lasts 4 hours after the last command. Continue in
a new session with "continue T-12", or let it run out, and the ticket returns to the queue.

## 6. Unattended workers

`batonworks-runner` takes tickets, starts an agent on each, keeps the hold alive, and stops the agent after a time limit.

> The runner **turns off the agent's own confirmation prompts**. Run it only in a container, as below.

Build one image per agent, from the repository:

```sh
docker build -f deploy/docker/runner.Dockerfile --build-arg AGENT_PACKAGE=@anthropic-ai/claude-code -t batonworks-runner-claude:0.3.0 .
docker build -f deploy/docker/runner.Dockerfile --build-arg AGENT_PACKAGE=@openai/codex             -t batonworks-runner-codex:0.3.0 .
docker build -f deploy/docker/runner.Dockerfile --build-arg AGENT_PACKAGE=opencode-ai               -t batonworks-runner-opencode:0.3.0 .
```

Start one. Put `BATONWORKS_TOKEN` and the key for the model in `runner.env`, with permissions 600:

```sh
docker run -d --name batonworks-runner --cap-drop ALL --security-opt no-new-privileges --env-file runner.env \
  -e BATONWORKS_URL=https://batonworks.example.com -e BATONWORKS_AGENT=claude -e BATONWORKS_CAPABILITIES=docs,python \
  batonworks-runner-claude:0.3.0
```

| Variable | Meaning |
|---|---|
| `BATONWORKS_AGENT` | `claude`, `codex`, `opencode` or `command` |
| `BATONWORKS_CAPABILITIES` | What it can do, matched against `requires` |
| `BATONWORKS_TICKET_TIMEOUT` | Stop the agent after this many seconds. Default 3600 |
| `BATONWORKS_LEASE_SECONDS` | How quickly a dead runner's ticket is given to another. Default 120 |

| What happens | What the runner does |
|---|---|
| The agent stops without ending the ticket | Reports a failure, which is tried again |
| The time limit passes | Stops the agent, reports a failure |
| It is asked to shut down | Stops the agent, puts the ticket back |
| It is killed | Nothing. The server takes the ticket back when the hold runs out |

Give every runner its own `work` token, limited to its projects: the agent it starts can read that token.

**Status:** the container and the `command` mode have been run. The `claude`, `codex` and `opencode` modes have **not
been tried with a real model yet**.

## 7. Other agents and existing services

| What you have | How to connect it |
|---|---|
| Another tool that reads `SKILL.md` | Install the skill in the folder it reads |
| An agent that can run commands | Tell it in its instructions to follow `SKILL.md` |
| A script or an API, without a model | A runner with `BATONWORKS_AGENT=command` |
| Anything else | The [HTTP API](technical.md#http-api) directly |

Build the runner image without `AGENT_PACKAGE` for this. A `command` worker reads the ticket from `ticket.json` in its working folder and ends it with the same client:

```sh
docker run -d --cap-drop ALL --env-file runner.env -e BATONWORKS_URL=https://batonworks.example.com \
  -e BATONWORKS_AGENT=command -e BATONWORKS_CAPABILITIES=lab -v $PWD/submit.sh:/opt/submit.sh:ro \
  -e BATONWORKS_COMMAND='sh /opt/submit.sh' batonworks-runner:0.3.0
```

```sh
# submit.sh
BATONWORKS=/home/batonworks/.agents/skills/batonworks-tickets/scripts/batonworks.py
if /opt/start-the-job > result.txt; then      # your own program, mounted like this script
  python3 $BATONWORKS attach result.txt && python3 $BATONWORKS done --summary "Job finished, see result.txt"
else
  python3 $BATONWORKS fail "The job could not be started"
fi
```

Failures are tried again, so submitting the same request twice must be harmless. For a job that runs for hours, end with
`release --after 2h "job 881 is running, check its result"` rather than keeping the worker busy. The ticket then no
longer counts against the equipment's limit in Batonworks.

## Problems

| You see | Do this |
|---|---|
| `not logged in` | Do step 2 in your own terminal |
| `cannot reach …` in Codex only | The network settings in step 3, with a DNS name |
| `bwrap: … Operation not permitted` in Codex | The sandbox cannot start. Ubuntu 24.04 restricts the user namespaces it needs; ask your administrator. Codex may offer to run commands *outside* the sandbox: know that this is what you approve |
| Claude Code still asks each time | The agent combined commands with `&&` or `cd`, or the path differs from the rule |
| `you no longer hold T-12` | The hold ran out or you took it over elsewhere. Stop, then look at `batonworks show T-12` |
| `cannot write Batonworks state` | Set `BATONWORKS_STATE_DIR` to a folder the tool may write to |
| The agent does not use the skill | Say "use the batonworks-tickets skill". For Codex, add the line to `AGENTS.md` |
| Certificate errors | Set `SSL_CERT_FILE` to your company's CA bundle. Do not turn verification off |
