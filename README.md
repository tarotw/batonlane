<div align="center">

<img src="docs/images/logo.svg" width="72" alt="Batonlane logo">

# Batonlane

**A self-hosted ticket queue and workflow handoff server for Claude Code, Codex and OpenCode**

[![License: Apache 2.0](https://img.shields.io/badge/license-Apache_2.0-1b4b9b)](LICENSE)
![Status: early](https://img.shields.io/badge/status-early-orange)
![Python 3.12+](https://img.shields.io/badge/python-3.12+-1b4b9b)
![PostgreSQL 15+](https://img.shields.io/badge/PostgreSQL-15+-1b4b9b)

**English** · [繁體中文](README.zh-TW.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md) · [한국어](README.ko.md)

[Quick start](#quick-start) · [How it works](#how-it-works) · [Documentation](#documentation) · [Status](#status)

</div>

Batonlane lets people and AI coding agents finish long pieces of work together. One person starts a job in Claude Code, a
colleague continues it in Codex, a third reviews it in the browser, and an unattended worker takes the slow step at
night. Everyone installs the same [agent skill](skill/batonlane-tickets/SKILL.md). There is no MCP server or plugin to set up.

The state of the work lives on your server, not in a conversation. Any session can be thrown away: the next person takes
the ticket, in whatever tool they use, and sees what was decided and which files were made.

<a href="docs/video/batonlane-en.mp4"><img src="docs/images/video-en.png" width="640" alt="Watch the introduction: 85 seconds, with subtitles"></a>

[Watch the introduction: 85 seconds, with subtitles](docs/video/batonlane-en.mp4). Also in [Chinese](docs/video/batonlane-zh-TW.mp4).

![The workflow builder: the steps as a graph with a lane for every person, and the interview next to it](docs/images/builder-en.png)

## Why Batonlane

| When a team works with coding agents | With Batonlane |
|---|---|
| The context is stuck in one person's chat | Every step ends with a handoff: summary, decisions, next steps, risks and files |
| Everyone prefers a different tool | Claude Code, Codex and OpenCode take tickets from the same queue |
| Nobody can say who approved what | Approval gates, named reviewers, and a history that cannot be rewritten |
| Each team has skills that others never find | One catalog, read from your git repository |
| The process is only in people's heads | An interview turns it into a workflow that anyone can start |

**A good fit** if work passes between several people and takes hours or days, such as test cycles, releases or
investigations. **Not a good fit** if you work alone in one session: your agent's own task list is enough.

## Features

- **Shared ticket queue.** Dependencies, priorities, retries, schedules, and limits for shared equipment.
- **Handoff between agents and people.** Pass a step to a colleague, put it off for two hours, or send it back to an
  earlier step with a reason.
- **People stay in control.** Approve, review and answer in the browser. Agents that people connect can never approve.
- **Workflow builder.** The page asks how you work, matches your steps to skills, and shows what is missing. It works with
  any OpenAI-compatible language model, or with built-in questions and no model.
- **Steps on the page.** Do a step together with the built-in agent, without an agent of your own. It works through MCP servers
  that you allow, and asks before every change. Needs a language model.
- **Skill catalog.** Collects the `SKILL.md` folders of all teams, and notices when someone's copy is out of date.
- **Unattended workers.** A runner takes tickets in a container and starts an agent, or your own script.
- **Runs in your network.** One stateless server and PostgreSQL, on Docker or Kubernetes. Sign-in with LDAP or Active
  Directory. The pages are in English and Traditional Chinese.

## How it works

```mermaid
flowchart LR
  subgraph tools["Each person's own tool"]
    CC["Claude Code"]
    CX["Codex"]
    OC["OpenCode"]
  end
  RUN["Runner<br/>unattended"]
  WEB["Browser<br/>build, approve, answer"]
  subgraph server["Your server"]
    API["Batonlane<br/>queue, scheduler, web page"]
    DB[("PostgreSQL")]
  end
  CC -->|skill| API
  CX -->|skill| API
  OC -->|skill| API
  RUN --> API
  WEB --> API
  API --- DB
```

1. **Build** a workflow in the browser, or write it as [YAML](examples/workflows/regression.yaml).
2. **Start** it. Batonlane creates a case with one ticket for each step.
3. **Work.** Ask your agent "what should I work on next?" It takes a ticket, does it, attaches the files and writes the
   handoff.
4. **Decide.** Where a step has a gate, a person approves it or sends it back. A new workflow is reviewed the same way before others can use it.
5. **Continue.** The next step goes to the next person, in their own tool, with everything they need to know.

![The page "Review": a colleague's result with its report, ready to accept or send back](docs/images/review-en.png)

### Terms

| Word | Meaning |
|---|---|
| **case** | One whole job, for example "validate build 12" |
| **ticket** | One step of a case, held by one worker at a time |
| **lease** | The time-limited hold on a ticket. A worker that disappears loses it, and a late one cannot write |
| **handoff** | What a worker leaves behind: `summary`, `decisions`, `next`, `risks` |
| **workflow** | A versioned YAML template that produces tickets |
| **gate** | A person approves before a step starts, or reviews it after |
| **resource** | Shared equipment with a limited number of slots |

Finished tickets are never reopened. `rework` copies the steps that must be redone, so the history stays true.

## Quick start

You need Docker with Compose. This starts Batonlane with made-up people and skills, and without a language model:

```sh
git clone https://github.com/tarotw/batonlane.git && cd batonlane
printf 'BATONLANE_DB_PASSWORD=%s\nBATONLANE_ADMIN_TOKEN=%s\n' "$(openssl rand -hex 16)" "$(openssl rand -hex 32)" > .env
docker compose -f compose.yaml -f compose.demo.yaml up -d --build --wait
```

Open `http://localhost:8080`, sign in as `alice` / `alice-demo`, and choose *Workflows → New workflow*.

**Connect your agent.** This needs Python 3.9+:

```sh
curl -fsSL http://localhost:8080/install.py | python3 -
python3 ~/.agents/skills/batonlane-tickets/scripts/batonlane.py login --url http://localhost:8080
```

Confirm the code in the browser, then ask your agent "what should I work on next?" Codex blocks network access by
default and does not reach `localhost`; see [its settings](docs/en/agents.md#codex).

**New to Batonlane?** [First steps](docs/en/quickstart.md) walks you through one job that passes from Alice to Bob and back, in
about ten minutes. Then try the [examples](examples/README.md).

**For real use,** give the server a DNS name with HTTPS and connect your company directory. Start with
[installing the server](docs/en/install.md).

## Documentation

| Guide | For |
|---|---|
| [First steps](docs/en/quickstart.md) | A ten-minute tour on your own machine, without a language model |
| [Examples](examples/README.md) | Small workflows to copy: rework, approval, parallel steps, a script as a worker |
| [Installing the server](docs/en/install.md) | Docker, Kubernetes, tokens, schedules, notifications, backup, upgrade |
| [Running workflows from OpenCode](docs/en/opencode.md) | For users: setting it up, from start to finish, what to say, problems |
| [Connecting agents](docs/en/agents.md) | Installing the skill, how agents hand work to each other, unattended workers |
| [Building workflows](docs/en/builder.md) | The interview, LDAP sign-in, the skill catalog, connecting a language model |
| [Doing steps on the web page](docs/en/web-steps.md) | Connecting other systems, who is calling, what is confirmed |
| [Technical reference](docs/en/technical.md) | Architecture, states, scheduling rules, HTTP API, database, security |
| [Moving it into a company](docs/zh-TW/handover.md) (Chinese) | Bringing it into a closed network, connecting GPT-6.2 Sol and OpenCode, three evaluations |
| [What has been verified](docs/en/acceptance.md) | Test results, and what nobody has tried yet |

## Status

Batonlane is early software. The [verification record](docs/en/acceptance.md) has the details.

| Checked | Not tried yet |
|---|---|
| One relay across the real Claude Code, Codex and OpenCode, with one operator | A team of several people |
| Every human step, in automated browser tests | Use by someone outside the project |
| LDAP sign-in with OpenLDAP and Samba's Active Directory | Microsoft's own Active Directory |
| The interview with built-in questions and a fake model | The interview with a real language model |
| Steps on the web page, with a fake model and made-up systems | The same with a real language model |
| The runner with a script | The runner with a real model |
| Kubernetes manifest validated | A real cluster, Windows, macOS |

The quick start was run from start to end with Docker, but with other base images for the server and the demo directory,
because the Debian package server was out of reach. If it fails for you, please
[open an issue](https://github.com/tarotw/batonlane/issues).

## Security limits

- **Gates control the process, not what anyone is able to do.** Someone with a `work` token can create a case
  that has no gates. Protect dangerous actions in the system that performs them.
- **A runner gives its token to the agent it starts,** and turns off that agent's confirmation prompts. Run it only in a
  container, with its own token, limited to its projects.
- **`/metrics`, `/install.py` and `/skill.tar.gz` need no login.** Keep the server on an internal network, or
  block those paths at the ingress.
- Capabilities such as `lab` route work. They are not permissions.

## Questions

<details>
<summary><b>Which coding agents work with Batonlane?</b></summary>

Claude Code, Codex and OpenCode have been tested. Other tools that read `SKILL.md` and can run a command should work too,
and anything else can use the [HTTP API](docs/en/technical.md#http-api).
</details>

<details>
<summary><b>Do I need an MCP server?</b></summary>

Not for connecting your own agent. The skill is a set of instructions and one Python script without dependencies, and talks to
your server over HTTP. [Steps on the web page](docs/en/web-steps.md) reach other systems through MCP servers.
</details>

<details>
<summary><b>Does Batonlane need a language model or an API key?</b></summary>

Not if people use their own agents: the workflow builder has built-in questions. A model makes the interview more flexible,
and [steps on the web page](docs/en/web-steps.md) need one. Unattended workers that start an agent need access to a model for that agent.
</details>

<details>
<summary><b>Does it read my conversations?</b></summary>

Conversations with your agent are never uploaded. Batonlane stores what the agent writes in tickets and what it attaches.
</details>

## Configuration

| Variable | Use |
|---|---|
| `BATONLANE_DATABASE_URL`, `BATONLANE_ADMIN_TOKEN` | Required. The admin token is only for issuing other tokens |
| `BATONLANE_PUBLIC_URL` | Address written into the installer and into links. Use a DNS name |
| `BATONLANE_WEBHOOK_URL`, `BATONLANE_REMIND_HOURS` | Gets a POST when a person is needed; hours until the first reminder, default 24 |
| `BATONLANE_LDAP_*`, `BATONLANE_LLM_*`, `BATONLANE_CATALOG_*` | Sign-in, language model and skills: see [building workflows](docs/en/builder.md) |
| `BATONLANE_TICK_SECONDS`, `BATONLANE_DB_POOL` | Default 5 and 10 |
| `BATONLANE_URL`, `BATONLANE_TOKEN`, `BATONLANE_AGENT`, `BATONLANE_CAPABILITIES`, `BATONLANE_TICKET_TIMEOUT`, `BATONLANE_LEASE_SECONDS` | Runner |

## Development

| Folder | What it is |
|---|---|
| `server/` | HTTP API, scheduler and web pages. Python 3.12+, FastAPI, PostgreSQL 15+ |
| `skill/batonlane-tickets/` | The skill and its command line client. Python standard library only |
| `runner/` | Unattended worker |
| `deploy/` | Dockerfiles and a Kubernetes manifest |

```sh
uv sync && uv run playwright install chromium
docker run -d --name batonlane-test-db -e POSTGRES_HOST_AUTH_METHOD=trust -p 127.0.0.1:5433:5432 postgres:17
BATONLANE_TEST_DSN=postgresql://postgres@localhost:5433/postgres uv run pytest -q
uv run ruff check . && uv run ruff format --check .
```

The tests create and drop their own database. They need no language model. With OpenLDAP's `slapd` installed they also
test signing in; without it those tests are skipped. `BATONLANE_TEST_CHROMIUM` names a Chromium you already have. Read the
comment at the top of [`service.py`](server/batonlane_server/service.py) before changing it: the scheduler depends on those
locking rules.

Bug reports, questions and corrections to the translations are welcome as
[issues](https://github.com/tarotw/batonlane/issues) or pull requests.

## License

[Apache License 2.0](LICENSE)
