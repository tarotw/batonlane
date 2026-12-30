# Technical reference

[繁體中文](../zh-TW/technical.md) · See also: [installing](install.md), [connecting agents](agents.md)

- [Architecture](#architecture)
- [Ticket states](#ticket-states)
- [Four rules that keep the scheduler correct](#four-rules-that-keep-the-scheduler-correct)
- [Claiming](#claiming)
- [Leases and retries](#leases-and-retries)
- [Rework](#rework)
- [The periodic tick](#the-periodic-tick)
- [Workflow files](#workflow-files)
- [HTTP API](#http-api)
- [Database](#database)
- [Dashboard](#dashboard)
- [The server's own agent](#the-servers-own-agent)
- [Ideas from Paperclip](#ideas-from-paperclip)
- [Security](#security)
- [Tests](#tests)

## Architecture

```mermaid
flowchart TB
  subgraph people["People's machines"]
    CC["Claude Code"] --> SK
    CX["Codex"] --> SK
    OC["OpenCode"] --> SK
    SK["batonlane-tickets skill<br/>SKILL.md + batonlane.py"]
  end
  subgraph site["Docker or Kubernetes"]
    API["batonlane-server, one or more<br/>API, scheduler, dashboard, skill download"]
    DB[("PostgreSQL")]
    RUN["batonlane-runner<br/>unattended worker"]
    API --> DB
    RUN -->|"claim, heartbeat"| API
  end
  SK -->|"HTTPS, work token"| API
  B["Browser"] -->|"HTTPS, approve token"| API
  API -->|"webhook"| IM["Chat or email"]
```

| Part | Does | Does not |
|---|---|---|
| **Server** (`server/`) | State, claiming, dependencies, gates, schedules, audit trail, serving the skill | Run people's agents or skills. Its own agent only reads, and gives advice |
| **Skill** (`skill/batonlane-tickets/`) | Teaches the agent the process and gives it a client | Keep process state. Locally there is only the login and the leases |
| **Runner** (`runner/`) | Takes a ticket, starts an agent, renews the lease, stops it in time | Judge the work or write the handoff |
| **Dashboard** (`server/batonlane_server/web/`) | What people do: decide, answer, look back | Serve agents |

| Decision | Reason |
|---|---|
| One skill is the only integration | All three tools read the same format and can run a command. Nothing to set up per tool |
| Plain HTTP and JSON | Any language or service can take part |
| PostgreSQL is also the queue | A change, its event and its notification are one transaction |
| Workers pull | It works behind NAT and in clusters. Nobody opens a port |
| Finished tickets are never reopened | History cannot be rewritten |
| Approving needs a different scope than working | Otherwise an agent could approve itself |

## Ticket states

```mermaid
stateDiagram-v2
  [*] --> blocked
  blocked --> approval: needs met, gate.before
  blocked --> ready: needs met
  approval --> ready: approved
  approval --> failed: refused
  ready --> running: claim
  running --> done: done
  running --> review: done, gate.after
  review --> done: accepted
  review --> ready: sent back, with a comment
  running --> waiting: ask
  waiting --> ready: answered
  running --> ready: release, retry, lease expired
  running --> failed: no attempts left, or fail --final
  failed --> blocked: a person retries
  running --> superseded: rework
```

Not drawn: `skip` turns any unfinished ticket into `skipped`, and cancelling a case turns its unfinished tickets into
`cancelled`. Both `done` and `skipped` satisfy a dependency. A case is `done` when all its tickets are closed, and opens
again if a ticket is added.

## Four rules that keep the scheduler correct

Change these only with great care. Each one has a test.

**R1. Lock the case row before changing anything inside the case.** Two tickets that finish at the same moment could
otherwise each miss the other, and a third that waits for both would stay `blocked` forever. The lock is
`FOR NO KEY UPDATE`. `FOR UPDATE` would block the foreign key check of a claim's event, and the two could wait for each
other.

**R2. Claims take turns, using one advisory lock.** "Is a slot free?" and "take the slot" must be one indivisible step.
If this ever becomes too slow, split the lock by project.

**R3. Only the current lease can change a running ticket.** Each claim makes a new lease id. A worker that comes back late
gets a 409 and cannot overwrite newer work.

**R4. Events are only added.** A database trigger refuses UPDATE and DELETE. Every change of state writes its event in the
same transaction.

## Claiming

A ticket can be claimed when all of this is true: it is `ready`, its case is open, `not_before` has passed, it is not
assigned to someone else, its project is visible to the token, the worker offers everything in `requires`, and every
resource it names has a free slot.

The order is `priority` (0 first), then tickets assigned to you, then the oldest.

Claiming one ticket by id skips the `requires` check, because a person chose it. If it cannot be claimed, the answer says
why, for example "T-12 is already held by bob".

## Leases and retries

| Situation | What happens |
|---|---|
| Interactive use | The lease lasts 4 hours. Any command on the ticket renews it |
| Runner | 120 seconds, renewed every 30 |
| The lease expires | Counts as a failure. The ticket is offered again |
| A failure that may be tried again | Waits 30, 60, 120… seconds, at most 1 hour. After 3 attempts it is `failed` and a person is told |
| `release`, `ask` | Not a failure. The attempt is given back |
| `--takeover` | A new lease for the same person. The old session is locked out |
| `done` sent twice with the same lease | The same answer twice, no error |

## Rework

The holder of T finds that the earlier step X was wrong:

1. The path is every ticket that T depends on *and* that depends on X, plus X and T.
2. Each is copied as a new ticket, with the reason. Copies depend on copies; other dependencies stay as they are.
3. The old ones become `superseded`.
4. Unfinished tickets outside the path that waited for an old one now wait for its copy.
5. Whoever takes a copy sees the old handoff and the old files.

A finished branch outside the path is *not* done again. Add a ticket by hand if it must be.

## The periodic tick

Each server does this every 5 seconds. No leader is needed.

- **Take back expired leases**, after locking the ticket and checking again.
- **Create scheduled cases.** The unique `external_ref` `schedule:<name>:<time>` makes one firing create one case, however
  many servers try. After downtime, one missed run is made up for.
- **Remind people** of a step that waits for someone: to take it, approve it, review it, answer it, or retry it. The first
  reminder comes after `BATONLANE_REMIND_HOURS` (24, and 0 turns it off), the next after twice that time, then four times. Any
  change starts a new wait. A step put off with `release --after` waits only from then on. Needs `BATONLANE_WEBHOOK_URL`.
- **Send notifications** from the outbox table. They may arrive twice, but are not lost.

## Workflow files

```yaml
name: regression                 # a-z 0-9 . _ -
title: Regression                # optional. What people see, in any language
description: Regression for a new build
inputs:                          # given when a case is created. Names in any language, without spaces
  - build                        # a line of text, required
  - { name: spec, label: Specification, type: file, accept: [.pdf], many: true, required: false, help: The released one }
steps:
  - key: plan                    # unique in the file
    title: Plan the regression for {{build}}
    instructions: Compare {{build}} with the last tested build.
    gate: { after: true }        # a person reviews the result
  - key: run
    title: Run the suite on {{build}}
    instructions: If the expected behaviour itself is wrong, use rework to go back to the plan.
    needs: [plan]                # steps that must be finished first
    requires: [lab]              # the worker must offer this
    resources: [testbed]         # takes a slot while running
    gate: { before: true }       # a person approves before it starts
    priority: 1                  # 0 to 4, default 2
    max_attempts: 2              # 1 to 20, default 3
    assignee: bob                # optional. Or @starter, whoever starts the case, or @anyone
    skill: bench-runner          # the skill the agent must use
    by: agent                    # person: done by hand, runners skip it
    gap: ""                      # a skill that is missing, listed on the Skills page
    deliver: Link to the logs    # what the next step must find
    asks: [{ name: loss, type: number }]   # what whoever does it gives. type: text, lines, number, date, choice (with options), file
    outputs: ["log-*.txt"]       # must be attached under these names, or `done` is refused
    approvers: [leo]             # who agrees before it starts, one after the other. Switches on `gate.before`
    reviewers: [nina, "mia, @other"]   # who accepts the result: nina first, then mia or anyone who did not do it
    results: [passed, failed]    # how it can turn out. `done` asks for one of them
    rework:                      # known ways back, to a step before this one
      - { to: plan, when: the plan missed something }
  - key: report
    title: Write the report
    needs: [run]
    only_if: { step: run, results: [passed] }   # else it is left out, and so is what waits only for it
```

- `{{name}}` is replaced by text. There are no expressions. A missing input is refused if it is required, and written as `-` if not. A file becomes `name (A-7)`.
- Duplicate keys, unknown `needs`, cycles and unknown fields are refused when the file is saved.
- Saving always makes a new draft version. A case keeps the version it started with.
- `*` in `outputs` stands for anything, and upper and lower case are the same. Files and links both count. Batonlane checks
  that they are there, not what is in them.
- `approvers` and `reviewers` switch on their gate. Without names, anyone with the `approve` scope decides. Skipping such a step is also
  theirs to decide. An administrator can stand in. `"ann, ben"` as one entry means that either is enough. The older `reviewer: ann` still works.
- `assignee: "bob, eva"` is offered to both, and belongs to whoever takes it.
- When a reviewer says no, the step is done again. With `back_to` they send it to an earlier step instead. Then all steps from there on are done again.
- A step with `only_if` must need the step it asks about. A step whose needs were all left out is left out as well. A step with results cannot be
  skipped, because what comes next depends on it.
- There are no other expressions: a person or an agent says how it turned out, and the history shows who.

## Trial runs and reviews of workflows

- A new version is a draft, and only its author sees it, until they ask for a review. Then others can see and try it too. In a **trial**, every step belongs to the person
  who started it, and gates and reviewers are left out. Nobody else sees the case, its tickets, files or events. It is not a rehearsal:
  approved calls to other systems are carried out.
- **The author never opens their own version.** Another person with `approve` does, and if one was named, only that one.
- **A change to someone else's workflow is decided by the owner,** who is whoever saved its first version.
- The owner may go back to a version that was open before. An `admin` token may open any version. A token with only `work` may open none.
- A review is tied to the version that was open when it was asked for. If that has changed, the decision is refused, and the author asks again.
- The owner can [archive, restore and delete](builder.md#archiving-and-deleting) a workflow, but only in person (signed in on the web page,
  or with `approve`): an agent's token with only `work` cannot. Archiving turns the open version into `retired` and notes it in
  `workflow_shelf`, so everything that looks for `active`, old copies of the skill included, no longer lists it. The numbers of
  deleted versions are not used again. The name is free for anyone.

## HTTP API

All paths start with `/v1` and need `Authorization: Bearer <token>`. `X-Batonlane-Platform` is optional and only recorded.
The server also publishes an interactive description at `/docs`.

"lease" means the body must contain the `lease` from the claim.

| Method and path | Needs | Body and notes |
|---|---|---|
| `GET /me` | any | Name, scopes, projects |
| `POST /cases` | work | `project`, `title`, `goal`, and either `workflow` + `inputs` or `steps`. The same `external_ref` returns the existing case. `trial`: a version of the workflow to try, see [below](#trial-runs-and-reviews-of-workflows) |
| `GET /cases?state=`, `GET /cases/{id}` | any | List; or one case with steps, handoffs, files and questions |
| `GET /cases/{id}/events?after=` | any | Audit trail, 500 at a time |
| `POST /cases/{id}/tickets` | work | One step, as in a workflow. `needs` holds ticket ids |
| `POST /cases/{id}/cancel` | approve | `text` |
| `POST /claim` | work | `capabilities`, `case`, `ttl`, `wait` (up to 25 s). 204 when there is nothing |
| `POST /tickets/{id}/claim` | work | `ttl`, `takeover` |
| `GET /tickets?state=&mine=`, `GET /tickets/{id}` | any | `state` may be repeated |
| `POST /tickets/{id}/heartbeat` | lease | Renews it |
| `POST /tickets/{id}/note` | lease | `text` |
| `PUT /uploads/{name}` | work | The file as the body, up to `BATONLANE_MAX_FILE_MB` (25). Answers with `U-…`, the value of a file field in `inputs` or `values`. Only for whoever uploaded it, and deleted after a day if unused |
| `POST /tickets/{id}/fill` | lease | `values` for the `asks` of the step. A file field takes `U-…`, a link, or an `A-…` of the same case, also as a list |
| `PUT /tickets/{id}/files/{name}?lease=` | lease | The file as the body, with the same limit |
| `POST /tickets/{id}/links` | lease | `name`, `uri` |
| `POST /tickets/{id}/done` | lease | `handoff`: `summary` (required), `decisions`, `next`, `risks`. Optional `skill_version`. 422 with the names while `outputs` are missing |
| `POST /tickets/{id}/ask` | lease | `text`, and `options`: up to 6 likely answers |
| `POST /tickets/{id}/suggest` | work | `text`. For the owner of the workflow. At most 5 per person and ticket |
| `GET /suggestions?workflow=`, `POST /suggestions/{id}/close` | any; owner in the browser, or approve | Open suggestions; one is dealt with |
| `POST /tickets/{id}/release` | lease | `text`, `after` (seconds), `to` |
| `POST /tickets/{id}/fail` | lease | `text`, `retry` |
| `POST /tickets/{id}/rework` | lease | `target`, `text` |
| `POST /tickets/{id}/decision` | approve | `approve`, `comment`, `back_to`: an earlier ticket that has to be done again |
| `POST /runs/{id}/back` | owner, in the browser | `target`, `text`: like `rework`, for a step on the page |
| `POST /tickets/{id}/answer`, `/retry`, `/skip` | approve | `text` |
| `GET /artifacts/{id}` | any | The file, or `{"uri": …}` for a link |
| `GET /workflows`, `POST /workflows` | any, work | The YAML file as the body |
| `POST /workflows/{name}/{version}/activate` | approve | Opens it without a review, if you are [allowed to](#trial-runs-and-reviews-of-workflows) |
| `GET /reviews` | any | Versions that wait for a review, with the version from before, and what was decided about yours |
| `POST`, `DELETE /workflows/{name}/{version}/review` | work, author | `reviewer`, `note`: ask for a review; take it back |
| `POST /workflows/{name}/{version}/decision` | approve, not the author | `approve`, `comment`. Needs a comment to send it back. 409 if another version was opened meanwhile |
| `POST /workflows/{name}/archive`, `/restore` | its owner in person, or admin | Archives it; brings back the version that was open. While it is archived, starting, trying, changing and reviewing it answer 409 |
| `DELETE /workflows/{name}` | its owner in person, or admin | Deletes every version for good. 409 unless it is archived |
| `DELETE /workflows/{name}/drafts` | the author in person | Deletes one's own versions that were never open |
| `GET /schedules`, `PUT /schedules/{name}` | any, approve | `cron`, `timezone`, `workflow`, `project`, `title`, `inputs`, `enabled` |
| `GET /resources`, `PUT /resources/{name}?capacity=` | any, admin | |
| `POST /tokens`, `DELETE /tokens/{principal}` | admin | `principal`, `scopes`, `projects`, `label` |
| `GET /auth`, `POST /auth/session`, `DELETE /auth/session` | none | Is there a directory; sign in with `username`, `password`; sign out. Sets an HttpOnly cookie |
| `POST /device`, `POST /device/token` | none | An agent asks to be connected and fetches its token. 202 until a person confirms |
| `GET /device/{code}`, `POST /device/{code}/confirm` | person | |
| `GET /agents`, `DELETE /agents/{id}` | any, person | Your connected agents |
| `GET /people?q=` | work | Colleagues by account or name |
| `GET /skills`, `GET /skills/{name}`, `GET /skills/{name}/files` | any | The catalog with gaps and problems; one skill; its folder as tar.gz |
| `POST /skills`, `DELETE /skills/{name}` | work | `body`: a SKILL.md |
| `GET /designs`, `POST /designs`, `GET/PUT/DELETE /designs/{id}` | work, owner | Drafts. `PUT` needs the `rev` you saw, and answers 409 if it is old. `proposed` holds what the model understood and the person has yet to confirm, by adding the topic to `settled`. `ahead` is how many wait in the queue before this one |
| `POST /consults`, `GET /consults/{id}?wait=` | work, own | `text`, `ticket`: a question to the server's agent; the answer, waiting up to 25 seconds |
| `POST /tickets/{id}/check` | holder | `lease`, `handoff`: have it read before `done`. The answer comes from `/consults/{id}`; no `id` means nothing to wait for |
| `POST /designs/{id}/say`, `/again`, `/publish` | work, owner | `text`; repeat the last answer, with `mode` `llm` or `guided`; save it as a draft version, which answers 422 while something is `open` |
| `POST /tickets/{id}/run` | person | `takeover`, `lang`: do the step [on the web page](web-steps.md), or go on with it. 422 with the reason if that is not possible |
| `GET /runs`, `GET /runs/{id}`, `GET /runs/{id}/calls/{n}` | person, own | What you have open; one with its messages, calls and `live` text; the whole result of one call |
| `POST /runs/{id}/say`, `/stop`, `/again` | person, own | `text`, also while it works; stop it; try again after a problem |
| `POST /runs/{id}/decide` | person, own | `decisions`: for every waiting call `n`, `do` (`yes`, `no`, or `already` after an unknown outcome) and `reason` |
| `POST /runs/{id}/fill` | person, own | `values`, as above. The agent begins once everything required is there |
| `PUT /runs/{id}/files/{name}` | person, own | The file as the body, with the same limit |
| `POST /runs/{id}/done`, `/leave` | person, own | `handoff`: finish the step; `text`: give it back |

Without a login: `/.well-known/jwks.json`, `/healthz`, `/readyz`, `/metrics`, `/` (dashboard), `/install.py`, `/skill.tar.gz`, `/docs`.

Errors are `{"detail": "…"}`, written so that an agent knows what to do next.

| Status | Meaning |
|---|---|
| 401 | The token is missing, wrong or revoked |
| 403 | The token lacks the scope |
| 404 | It does not exist, or this token may not see it |
| 409 | The state does not allow it, or you no longer hold the ticket |
| 422 | Something in the request is wrong |

A worker without the skill needs only this:

```sh
curl -sX POST $BATONLANE/v1/claim -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"capabilities": ["lab"], "ttl": 600, "wait": 20}'
# {"lease": "…", "ticket": {"id": "T-12", …}, "context": {…}}
curl -sX POST $BATONLANE/v1/tickets/T-12/done -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"lease": "…", "handoff": {"summary": "38 of 40 cases pass"}}'
```

## Database

The schema is in [`schema.sql`](../../server/batonlane_server/schema.sql) and is applied on every start.

| Table | Holds |
|---|---|
| `cases`, `tickets`, `ticket_deps` | The work and its order. A check constraint ties `running` to having a lease |
| `questions`, `artifacts` | Questions with answers; files and links. Without `ticket_id`: given at the start |
| `uploads` | Files that are uploaded and not used yet, for a day |
| `events` | The audit trail |
| `workflows`, `schedules`, `resources` | Templates by version, cron entries, equipment |
| `workflow_reviews` | Who asked whom to pass which version, and the answer |
| `workflow_shelf` | Archived workflows, the highest version number that was used, and the owner once the first version is deleted |
| `tokens` | SHA-256 hashes, scopes, projects |
| `skills`, `catalog_status` | The skill catalog |
| `suggestions` | What people who ran a workflow would change about it |
| `designs` | Unfinished workflows with their conversation. Deleted when finished |
| `device_logins`, `login_failures` | Agents waiting to be confirmed; wrong passwords of the last day |
| `consults` | Questions to the server's agent and its answers, for 30 days |
| `runs`, `run_calls`, `run_jobs` | Steps on the web page: the conversation, every call to another system with its state, and long work that is followed |
| `jobs` | Work for the model that waits or is being done, for all servers. See below |
| `outbox` | Notifications that have not been delivered |

## Dashboard

A few files without a build step or outside resources. It uses the same API as everyone else. It refreshes every 15
seconds, but not while you are writing. English or Traditional Chinese follows the browser and can be switched.

| Page | Shows |
|---|---|
| Home | The three things to do here, and what you are in the middle of |
| Workflows | What everyone can run, and your own that are not open yet |
| Runs | Every case you may see, and whose turn it is |
| Review | Results, approvals and questions; new and changed workflows |

The page for schedules, `/#/schedules`, works but is not in the menu.

## The server's own agent

`agent.py` runs a model with tools, guides (`SKILL.md` files opened on demand) and a checked answer. It knows nothing about
interviews, and keeps nothing between two runs: the state is in PostgreSQL, so many people can be served by any number of
servers. It has three uses:

| File | Does | May change |
|---|---|---|
| `interviewer.py` | Interviews people about their work | A draft, after `grill.apply` checked the change |
| `helper.py` | Answers `consult`, and reads a handoff before `done` | Nothing |
| `runs.py` | Does steps on the web page | What a person approves, in the systems listed in `connections.yaml` |

**The helper advises, and the rules above decide.** Claims, leases, gates and states never wait for a model or listen to one.
The client gives a handoff check 60 seconds and then finishes the step. The model does not write commands either: it picks an
action and a target, the server checks both against the current state, and only then builds the command.

**Work for the model waits in the table `jobs`** (`work.py`), and any server with a free place takes it. A job names a row
and holds a `claim`, which its server renews. If a server dies, another one starts the work again after
`BATONLANE_ALIVE_SECONDS`; one that is stopped in an orderly way hands it over at once. An answer is saved and its job deleted
in one transaction, and only under the current claim, so a late answer from a server that was believed dead changes nothing.
After three servers it is given up with a message. Each person has at most `BATONLANE_LLM_PER_PERSON` places, and whoever has
none in use goes first. `/metrics` has the number of waiting and working jobs and the age of the oldest waiting one.

**A step on the web page** (`runs.py`) is one more worker: it holds the ticket under a lease with the `work` scope, and all rules above
apply to it. The conversation is saved before and after every call to the model. Each call to another system is a row in
`run_calls`, written before it is sent. After a crash the next server therefore knows what was done, repeats what only
reads, and asks the person about a change without an answer. These steps wait in the same queue, in places of their own
(`BATONLANE_RUN_CONCURRENCY`), so that they do not hold up interviews.
`following.py` asks other systems about long work, without the model. Each answer renews the lease, because the limits for
equipment count the steps that are running.

Answers are kept for 30 days for the person who asked. The history of the case shows the question, but not the answer, because
it may rest on projects that other readers of the case cannot see. A handoff check reads only the project of the case.

## Ideas from Paperclip

[Paperclip](https://github.com/paperclipai/paperclip) (MIT) manages teams of AI agents. These ideas come from reading its
documentation. **No code was taken from it.** Batonlane keeps its own core, because it solves a smaller problem: people who hand
work to each other, each with their own agent.

| Idea in Paperclip | In Batonlane |
|---|---|
| A task that promises a file is complete only when the file is really attached | `outputs` |
| The reviewer is not the author | `reviewer`, with `@other` |
| Stopped work is noticed, and an unchanged stop is not reported again and again | Reminders with growing pauses |
| A question to a person is a stored form with choices, not a sentence in a comment | `ask --option` |
| A run is tied to exact versions of its skills | Each step records which text of the skill was used. The client says when a copy differs from the team's |
| Agents report friction to a suggestion box | `suggest`, which the next edit of the workflow starts from |

Left out on purpose:

| Idea | Why not |
|---|---|
| Starting and waking agents by itself | People run their own agent and pull the work. For unattended steps there is the runner |
| Organisation chart, hiring agents, hierarchy of goals | The company directory and the case's goal are enough |
| Budgets and token costs | The agents run outside Batonlane, so it cannot measure what they use |
| An agent that watches over stopped work | It needs a model at all times. A reminder to a person does the job |
| Rules in an expression language | Workflows are written by people who do not program |

## Security

| Risk | Protection |
|---|---|
| An agent approves its own work | Approving needs the `approve` scope. Agents get `work` tokens |
| Someone waves their own work through | `reviewer: "@other"`, or a named reviewer. The interview suggests `@other`. Without a reviewer, anyone who may approve can approve their own |
| Someone changes a workflow that others rely on | The owner decides. Nobody opens their own version |
| Hostile text in a ticket or a file | The skill says such text describes the task and grants nothing. The real protection is the agent's own sandbox and permissions |
| Hostile text on the dashboard | Everything is written as text, never as HTML. Only `http` and `https` links are clickable. A content security policy blocks outside resources |
| A leaked token | Only hashes are stored. Tokens can be revoked and limited to projects. The dashboard keeps its token until the tab closes |
| A stolen session | The cookie is HttpOnly and SameSite=Strict, and changes also need a header that another website cannot send |
| An agent signs in as its user | Sessions come only from a password. Agents get `work` tokens, and cannot confirm other agents or open workflows |
| Hostile text in the interview or a skill | The interviewer's tools only read what everyone who signs in may read. Otherwise it can only propose changes to a draft, which a person sees, and another person passes |
| Hostile text in a ticket or file that the helper reads | It has no tool that changes anything, and reads with the rights of whoever asks. Commands it proposes are checked and quoted. Its advice may still be wrong, which is why the skill tells agents to check it |
| Hostile text in a ticket, a skill or another system misleads the agent on the web page | It reaches only the tools an administrator listed. Every change waits for a person who sees exactly what is sent. A skill cannot name an address |
| Another system gets a token and uses it elsewhere | A signed token is for one system and five minutes. Redirects are not followed |
| A changed skill | It comes only from your own server, over HTTPS |
| A runner can do too much | Its container is the boundary: not root, no capabilities, no service account, limited network |

What Batonlane does **not** protect against:

- **Gates control the process, not abilities.** A `work` token can create a case without gates. Protect dangerous actions
  in the system that carries them out.
- **A runner's token is visible to the agent it starts.**
- **The tool name in the history is what the client said.** It is information, not proof. The person's name comes from the
  token.
- **The skill version is also what the client said**, and covers only the text of `SKILL.md`, not its scripts.
- Conversations are never uploaded, but whatever an agent writes in a handoff or attaches is stored. Decide with your team
  what may go in.

## Tests

```sh
uv sync && uv run playwright install chromium
BATONLANE_TEST_DSN=postgresql://postgres@localhost:5433/postgres uv run pytest -q
```

| File | Covers |
|---|---|
| `tests/test_flow.py` | The four rules under parallel load, gates, retries, rework, schedules, project limits |
| `tests/test_cli.py` | The installer and the client, run the way agents run them |
| `tests/test_accounts.py` | Signing in with a real OpenLDAP, TLS, groups, connecting agents |
| `tests/test_grill.py` | The interview, the prompt and the checks, without server or database |
| `tests/test_interviewer.py` | The agent: tools, guides, limits, going on without tools, 30 interviews at once |
| `tests/test_runs.py` | Steps on the web page: identity, confirming, stopping, crashes, long work, the page itself, and the example from start to end |
| `tests/test_interview_extras.py` | The question about confidential data, the equipment tool, showing what is being read |
| `tests/test_helper.py` | Help for workstations: rights, checked proposals, handoffs, going on without a model |
| `tests/test_builder.py` | Catalog, drafts, a fake model server with every kind of failure, finishing |
| `tests/test_reviews.py` | Trials that only one person sees, who may open which version, and the way from a trial to everyone in a real browser |
| `tests/test_builder_page.py` | Building and starting a workflow in a real browser |
| `tests/test_relay.py` | Promised results, reviewers, reminders, options, skill versions, suggestions |
| `tests/test_ways.py` | Several people who decide in turn, branches, ways back, work by hand, by API and on the page |
| `tests/test_interviews.py` | Eleven workflows from played interviews, run in every way they can go |
| `tests/test_dashboard.py` | Every human step, in a real browser, including hostile content |

`tests/load.py` is not part of `pytest`. It measures many interviews at the same time, with a made-up model.

There is no CI yet. None of these tests uses a real model; for that see [the model check](builder.md#the-language-model).
