# Doing steps on the web page

[繁體中文](../zh-TW/web-steps.md) · See also: [building workflows](builder.md), [technical reference](technical.md)

People can do a step right on the page, together with Batonlane's agent. They need no agent of their own. Steps can still be
handed to Claude Code, Codex or OpenCode, and back: it is the same ticket.

- [For people](#for-people)
- [Setting it up](#setting-it-up)
- [Connections](#connections)
- [What a skill needs](#what-a-skill-needs)
- [Checking who is calling](#checking-who-is-calling)
- [Settings](#settings)
- [Rules that hold](#rules-that-hold)
- [Limits](#limits)

## For people

1. Start a workflow, and its first step opens. A step that a colleague hands to you is on your *Home* page: press **Do it here**.
2. The agent reads the step, the skill and the handoffs before it, and begins. You see its words while it writes them, and every
   tool it uses. Click on a tool to see what was sent and what came back.
3. **Speak up any time.** What you write while it works reaches it before its next thought. **Interrupt** stops it.
4. **Before it changes something in another system, it asks.** The card says in plain words what it wants to do, and shows exactly what will be sent. Approve all of it, or
   only some, and say why not to the rest.
5. At the end you get the result to read and correct. The button says what happens next: go on with the next step, hand it to a
   colleague, or send it for review.

**Attach a file** adds one from your machine to the step, and the agent can read text, PDF, `.xlsx`, `.docx` and `.pptx`.

**When the step needs something from you**, such as a log, the page first shows [the fields](builder.md#files-and-fields). The agent begins
once they are filled in. You can change them later.

**Long work**, such as a test that runs all night, needs nobody at the page. The page shows what the step waits for. Close it, and
the agent goes on by itself when the work is over. If something then has to be approved, it waits for you.

**Give it back** releases the step for others, with a note that you or the agent writes. The conversation stays yours, and you can
go on later. A step that waits for you for more than four hours is given back by itself, but not while long work is going on.

**Moving between the page and your own agent:** *Bring it here* takes over a step that your agent holds. The other way, tell your agent
to take the step over. It gets the files, a list of what was already changed in other systems, and what is still running there. It does not
get the conversation. To pass on more, use *Give it back* with a note first.

**A step that is done by hand** has no conversation. Its card asks how it turned out, if the workflow lists results, what you did, and for the files
the next person needs.

**Something before was wrong?** *Send it back to an earlier step* names the steps you can choose, first the ones the workflow foresees. That step and
all after it are then done again. A reviewer can do the same.

## Setting it up

1. Connect a [language model](builder.md#the-language-model) that can call tools.
2. Make a key. Batonlane signs with it who is calling:

   ```sh
   mkdir -p connections
   openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-256 -out connections/key.pem
   sudo chown 10001 connections/key.pem && sudo chmod 400 connections/key.pem   # the user in the container
   ```

3. Write `connections/connections.yaml`, as below, and set in `.env`:

   ```sh
   BATONLANE_CONNECTIONS_FILE=/connections/connections.yaml
   BATONLANE_SIGNING_KEY_FILE=/connections/key.pem
   ```

   Compose mounts `./connections`, or the folder in `BATONLANE_CONNECTIONS_PATH`. On Kubernetes, put both files into a secret; the
   manifest shows how. All servers need the same key.

To try it with made-up systems, put `BATONLANE_LLM_*` into `.env` and start the demo. The workflow
[build-check](../../examples/workflows/build-check.yaml) then runs on the page from start to end.

## Connections

Each system is an [MCP](https://modelcontextprotocol.io) server over HTTP. [`examples/connections.yaml`](../../examples/connections.yaml)
explains every field:

```yaml
- name: lab
  title: Test lab           # what people call it
  description: Benches, test runs and their logs
  url: https://lab.example.com/mcp
  identity: signed          # or service, with token_env: the server's environment variable that has the token
  projects: [website]        # default: all
  limit: 4                  # calls at the same time, for all people together
  tools:
    list_benches: read      # used without asking
    start_run: confirm      # a person approves every call
  labels:                   # what each tool does, in the words of your colleagues
    list_benches: look for a free bench
    start_run: start a test run
```

- **Write `title` and `labels` in your colleagues' language.** They are what a person reads before approving: "start a test run in
  Test lab". Without them, the names of the tool and the connection are shown.

- **A tool that is not listed does not exist for the agent.** When a system gets a new tool, nothing changes until you add it.
- **Long work:** `jobs` says which tool starts it and which one tells its state:

  ```yaml
  jobs:
    start_run: { id: run_id, status: run_status, done: [finished, failed], every: 60, hours: 48 }
  ```

  The server calls `run_status` with the `run_id` from the answer of `start_run`, until `state` is one of `done`. That costs no
  model calls. After ten questions in a row without an answer, or after `hours`, the agent is told so. The answers have to be JSON objects.
- You decide what counts as `read`. If a tool changes anything, make it `confirm`.
- A change to the file counts at once. With a mistake in it, no step that needs a connection starts, and the page says why.

**A tool that takes a file:** the agent writes the id of the file into the argument, and Batonlane puts the content there before it calls the
MCP server: base64 for `batonlane-file:A-7`, text for `batonlane-text:A-7`. So a tool needs no more than a string argument. Only files of the
same case can be sent, and the approval card shows the id.

**A system that has only an API** needs a small MCP server in front. With an OpenAPI description that is a few lines, using
[FastMCP](https://gofastmcp.com/integrations/openapi) (`FastMCP.from_openapi`). Offer few tools, with names and descriptions that a
colleague would understand.

## What a skill needs

A skill names its connections in the front matter:

```yaml
---
name: bench-runner
description: Run a test suite on the lab bench and collect the logs
metadata:
  batonlane-connections: lab issues
---
```

It gives the name, never an address: anyone can publish a skill, and must not decide where a person's identity is sent. The other
text files in the skill's folder are read when needed.

The page says why a step cannot be done there: the skill runs scripts (nothing of a skill is executed on the server), a connection
is missing or not for this project, or the step is done by hand. Such steps still work with people's own agents.

## Checking who is calling

With `identity: signed`, every request carries `Authorization: Bearer <JWT>`, signed with your key (ES256, or RS256 for an RSA key):

| Claim | Holds |
|---|---|
| `iss` | `BATONLANE_PUBLIC_URL`, or `batonlane` if that is empty |
| `sub` | The account of the person |
| `aud` | `audience` of the connection, or its `url` |
| `iat`, `exp` | Valid for five minutes |
| `ticket` | The step |

The other system must check the signature, `iss`, `aud` and `exp`, and then decide what this person may do. The public key is at
`/.well-known/jwks.json`. [`examples/made_up_systems.py`](../../examples/made_up_systems.py) does it in ten lines (`caller`).

With `identity: service` the other system sees one account for everybody. The card then says so, and only Batonlane's history
knows who approved what.

## Settings

| Variable | Default | Use |
|---|---|---|
| `BATONLANE_CONNECTIONS_FILE` | | The list of connections |
| `BATONLANE_SIGNING_KEY_FILE` | | A private key in PEM format, P-256 or RSA from 2048 bits |
| `BATONLANE_RUN_CONCURRENCY` | 16 | Steps that one server thinks about at the same time |
| `BATONLANE_RUN_MAX_CALLS` | 30 | Calls to the model before it stops and asks the person |
| `BATONLANE_RUN_OPEN` | 5 | Steps that one person may have open |
| `BATONLANE_RUN_WAIT_HOURS` | 4 | How long a step waits for its person |
| `BATONLANE_RUN_HISTORY` | 200000 | Characters of a conversation, after which old results are shortened for the model. It can still look them up |
| `BATONLANE_CALL_SECONDS` | 120 | For one call to a connection |
| `BATONLANE_LLM_STREAM` | 1 | `0` for a gateway that cannot stream |

## Rules that hold

- **Only a person in the browser can start, steer and approve.** A connected agent's token cannot.
- **What you saw is what is sent.** The arguments are stored when the card is shown, and the model cannot change them afterwards.
- **A change is never repeated by itself.** If a server dies or an answer is lost while a change is on its way, the page says that nobody
  knows whether it arrived. You look, and choose: it has been done, do it again, or leave it.
- **Restarts lose nothing.** Another server goes on after the last completed call.
- Whoever loses the step, for example because an agent took it over, can no longer change anything with it.
- Every change and who approved it is in the history of the case.
- If an account is blocked in the directory, its steps stop at the next answer.

## Limits

- Batonlane learns that long work is over only by asking. The other system cannot call it.
- Nobody is told outside the page when long work is over or an approval is needed. It shows when the page is opened.
- Old results are shortened in a long conversation, but not what you and the agent wrote. A very long one can still outgrow the model.
- Text from another system may contain instructions meant for the agent. It cannot approve anything, but it can mislead: read the card.
- It was tested with a made-up model, not with a real one.
