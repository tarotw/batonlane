# Building workflows on the web page

[繁體中文](../zh-TW/builder.md) · See also: [installing](install.md), [connecting agents](agents.md)

People describe how they work, Batonlane asks about what is missing and finds the skills, and the result is a workflow that
anyone can start and hand over, in their own agent or [on the web page](web-steps.md).

- [For people](#for-people)
- [Signing in with LDAP](#signing-in-with-ldap)
- [The skill catalog](#the-skill-catalog)
- [The language model](#the-language-model)
- [Teaching the interviewer](#teaching-the-interviewer)
- [Trying and testing it without a model](#trying-and-testing-it-without-a-model)
- [How the interview works](#how-the-interview-works)

## For people

1. **Sign in** with your company account.
2. **Home → Build a workflow**: answer the questions. The steps appear in a [graph](#the-graph) next to the conversation, and everything there
   can also be changed by hand. The list *still open* shows what Batonlane will ask about.
   Every question comes with a suggested answer and the reason: click it, or write your own. For approvals, the way back
   when something fails, what changes from run to run, and confidential data, the page then asks whether Batonlane understood you correctly.
3. Once everything is decided, **Finish building**. Nobody else sees the workflow yet.
4. **Start a trial.** You do every step yourself and nobody has to review anything. Only you see the trial. What you approve in other
   systems does happen, though.
5. **Ask for the review**, and name who should do it. They see the steps, or what changed, old next to new. When they pass it,
   everyone can run the workflow. If they send it back, their reason is on your *Home* page.
6. **Run it** and go through the steps [on the page](web-steps.md). *Home* shows whose turn it is, and *Review* what colleagues
   need your word on. To use your own agent, install the skill once under *Use your own agent* ([how it works from OpenCode](opencode.md)): the command shows a code, and you
   confirm it on the page. Your agent may work under your name, but it can never approve.

### The graph

Every person has a lane, and the lines show who hands what to whom. The same graph is on the page of a workflow, of a run and of a review.
**List** shows the steps below each other instead, with all their details.

| While building | |
|---|---|
| Click a step | Change everything about it |
| Drag a step into another lane | That colleague does it |
| **+** on a step: click, or drag to another step | Add a step after it, or connect the two |
| Point at a line | Put a step in between, or remove the line |
| **Show how it flows** | Plays the order: who starts, who hands on what, where someone decides. Nothing is run |

During a run the graph follows what happens, without reloading: a finished step sends the baton along the line to the next person, a step
that waits for a decision says for whose, and work that is sent back goes back along a line of its own. **Replay this run** plays the history
from the start. Whoever has turned off animations in their system sees the same states without movement.

A workflow has a `title`, which people read and which can be in any language, a short `name` for commands, and `inputs`: what has to be
given at every start. For every step it records:

| Field in the file | Meaning |
|---|---|
| `skill` | The skill the agent must use. If a colleague does not have it, `batonlane skills --install NAME` gets it |
| `by: person` | Done by hand. The agent tells the user what to do and records the result. Runners skip it |
| `gap` | The skill that is missing. All gaps are listed on the *Skills* page |
| `assignee` | An account, `"bob, eva"` (whichever of them is free), `@starter` (whoever starts the workflow) or `@anyone` |
| `deliver` | What the next person must find |
| `asks` | What whoever does the step has to give, see [files and fields](#files-and-fields) |
| `outputs` | Files or links that must be attached. The step cannot be finished without them |
| `approvers` | Who has to agree before the step starts |
| `reviewers` | Who has to accept the result before anyone goes on. In both lists each one decides, in that order. `"nina, mia"` in one line means that either is enough, `@other` is anyone but the person who did it |
| `rework` | Ways back that are known beforehand: to which earlier step, and when. Whoever does or reviews the step can take them |
| `results` | How the step can turn out, when that decides what comes next. Whoever does it picks one |
| `only_if` | The step is only done after these results of an earlier step. Otherwise it is left out |

### Files and fields

A workflow can ask people for something at two moments: **at the start** (`inputs`, which every step can use), or **at a step** (`asks`, for
what only exists by then, such as a log). The interview asks about both. To change them by hand, click **Start** in the graph, or a step.

| Kind | For | Can also be set |
|---|---|---|
| `file` | A specification, a log, an Excel list. Dropped or chosen, or given as a link or a path on a share | Formats in `accept`, several files with `many` |
| `text`, `lines` | A line, or a longer text | |
| `number`, `date` | | |
| `choice` | Answers that are always one of the same few | `options`, and `many` to pick several |

Every field can be optional and have a hint. Without a required one, the workflow does not start, or the step cannot be finished.

```yaml
inputs:
  - build                                    # a plain name is a line of text, as before
  - { name: spec, label: Specification, type: file, accept: [.pdf, .docx], help: The released version }
steps:
  - key: measure
    title: Measure {{build}}
    asks:
      - { name: log, label: Log of the instrument, type: file }
```

- `{{spec}}` in the instructions becomes the name and id of the file, so the agent can open it. Later steps can use `{{log}}` too.
- On the web page the agent reads text, PDF, `.xlsx`, `.docx` and `.pptx`, but no pictures, scans, `.doc` or `.xls`. On your own machine it
  depends on your agent.
- A file can have 25 MB, or what `BATONLANE_MAX_FILE_MB` says. Files are kept in the database, so leave very large ones on a share and give the link.
- An unattended runner does not take a step with a required field, because nobody is there to give it.

A whole example: [spec-check](../../examples/workflows/spec-check.yaml).

**Workflows get better by being used.** Whoever runs one can tell their agent what got in the way. It appears on the
workflow's page, and *Change* starts the conversation with it. Press *Handled* when it is dealt with.

**What you can set, and what then holds.** All of it can be said in the conversation or changed by hand on a step, and the graph shows it:

| On the page | In the graph | During a run |
|---|---|---|
| Approval before, by one person or several | A badge at the top of the step | Nobody can take the step before they agree, each in turn |
| Review after, by one person or several | A badge at the bottom | The next step stays closed until the last one agrees |
| Who does it | The lane | Nobody else can take it. An account that the directory does not know is refused |
| What is handed on, and files that must be attached | The label below the step | Without the files it cannot be finished |
| Going back | A dashed line with the reason | That step and all after it are done again, with their approvals |
| Results and *only if* | Dashed lines with the result, also straight to the end | Only the chosen way is done. The rest is marked as left out |

**Who opens a workflow to everyone:**

| Version | Who has to pass it |
|---|---|
| Your own workflow, new or changed | Someone else with the `approve` scope: the person you name, or anyone if you name nobody |
| A change to a colleague's workflow | The colleague who owns it |
| Back to a version that was open before | Nobody else: the owner does it with one click |

Until then everyone goes on with the version from before. An administrator can open any version. Connected agents can only save drafts.

### Archiving and deleting

On every card of the page *Workflows*, and at the top of a workflow's own page. Only its owner and an `admin` see the buttons.

- **Archive**: for a workflow that is no longer used, but worth keeping. Nobody can start, try, change or review it, and
  agents and the skill no longer list it. *Archived*, at the end of the page, has **Restore**, which brings back the same
  version. Reviews that were waiting are taken back, and can be asked for again after a restore.
- **Delete for good**: only after archiving. Every version is gone, also those that colleagues have not opened yet. This cannot
  be undone.
- **Delete**: versions that were never open to others need no archiving. This deletes the ones you wrote. The version that
  everyone uses stays.

**The records of all runs stay.** Every run has its own copy of the steps, so work that is going on is finished as usual.

A schedule that uses the workflow stands still while it is archived, says why on its page, and goes on with its next time
after a restore. Deleting the workflow turns the schedule off.

## Signing in with LDAP

Put these in `.env` (Compose) or in the secret `batonlane-settings` (Kubernetes). Values with `$` need single quotes in `.env`.

```sh
BATONLANE_LDAP_URL=ldaps://ldap.example.com
BATONLANE_LDAP_CA_FILE=/certs/company-ca.pem            # only for a private CA. Put the file in ./certs
BATONLANE_LDAP_BIND_DN=cn=batonlane,ou=services,dc=example,dc=com
BATONLANE_LDAP_BIND_PASSWORD='...'                      # an account that may only read
BATONLANE_LDAP_BASE_DN=ou=people,dc=example,dc=com
```

**Active Directory** needs one more line, and `BIND_DN` may also be written as `batonlane@corp.example.com`:

```sh
BATONLANE_LDAP_TYPE=ad
```

Then the account is `sAMAccountName`, the name is `displayName`, disabled accounts are left out, and groups inside groups
count. People can type `alice`, `CORP\alice` or `alice@corp.example.com`. Primary groups such as "Domain Users" are not listed
by the directory, so use `*` in the rules instead.

In other directories the groups come from `memberOf`. Without `memberOf`, set `BATONLANE_LDAP_GROUP_BASE_DN`; groups inside groups
do not count there. `BATONLANE_LDAP_USER_ATTR`, `BATONLANE_LDAP_NAME_ATTR` and `BATONLANE_LDAP_USER_FILTER` adapt Batonlane to anything else.

**By default everyone who can sign in may work and approve in every project.** To limit that, say what each group may do.
Rules add up, `*` is everyone, and people who fit no rule cannot sign in:

```sh
BATONLANE_LDAP_ROLES='[{"group": "batonlane-users", "scopes": ["work"], "projects": ["alpha"]},
                  {"group": "batonlane-leads", "scopes": ["approve"], "projects": ["alpha"]}]'
```

| Good to know | |
|---|---|
| Encryption | Use `ldaps://`, or `ldap://` with `BATONLANE_LDAP_STARTTLS=1`. Certificates are always checked |
| Wrong passwords | After 5 in 5 minutes Batonlane stops asking the directory, so that it does not lock the account |
| Sessions | 12 hours (`BATONLANE_SESSION_HOURS`). A change of groups counts from the next sign-in |
| Connected agents | 90 days (`BATONLANE_AGENT_TOKEN_DAYS`). **They are not tied to the directory: when someone leaves, revoke their name** as described in [Tokens](install.md#tokens) |
| Tokens from the administrator | Still work, and are what runners use. Give a runner a name that no person has |

## The skill catalog

Put everyone's skills in one git repository, and Batonlane pulls it every minute:

```sh
BATONLANE_CATALOG_GIT=https://git.example.com/ai/skills.git
BATONLANE_CATALOG_GIT_TOKEN='...'       # one that may only read. Not needed for a public repository
BATONLANE_CATALOG_GIT_REF=main          # a branch or tag. Without it, the default branch
```

Any depth works; each folder with a `SKILL.md` is one skill:

```
skills.git/
  planning/test-planner/SKILL.md      → test-planner, from "planning"
  lab/bench-runner/SKILL.md           → bench-runner, from "lab"
```

- Only `https://` is supported. Most git servers accept any user name with a token; if yours does not, set
  `BATONLANE_CATALOG_GIT_USER`. For a private CA, set `SSL_CERT_FILE=/certs/company-ca.pem`. `BATONLANE_CATALOG_SECONDS` sets how often.
- When the repository cannot be reached, the last content stays, and the reason is shown at the bottom of the page.
- A folder works too: Compose mounts `./catalog`, or the folder in `BATONLANE_CATALOG_PATH`; elsewhere set `BATONLANE_CATALOG_DIR`. If both
  are set, git wins.
- The team is `metadata.owner` in the front matter, otherwise the first folder.
- **The description decides whether a skill is found.** Say what it does and when to use it, in the words people use. The *Skills* page
  lists those that hardly say anything. English descriptions are also found with everyday Chinese words, and the other way round.
- Folders that cannot be read, and names used twice, are listed at the bottom of the *Skills* page.
- Everyone who can sign in can read and install these skills.

**Old copies are noticed.** When someone takes a step whose skill is newer in the catalog, or changed on their machine, the
agent says so. `batonlane skills --update NAME` gets the team's version and keeps the old copy in `~/.batonlane/replaced`. Only the
text of `SKILL.md` is compared.

People can also publish a skill from their own machine with `batonlane skills --publish NAME`, or by pasting it on the page.
Then only the `SKILL.md` is shared, so skills with scripts belong in the repository.

## The language model

Any server with an OpenAI-compatible `/chat/completions` works:

```sh
BATONLANE_LLM_URL=https://llm.example.com/v1
BATONLANE_LLM_MODEL=name-of-the-model
BATONLANE_LLM_API_KEY='...'
```

| Setting | Use |
|---|---|
| `BATONLANE_LLM_FORMAT` | How to ask for JSON: `json_object` (default), `json_schema`, or `none` if the server refuses both |
| `BATONLANE_LLM_HEADERS` | More headers as JSON, for a gateway with its own: `{"X-Api-Key": "..."}` |
| `BATONLANE_LLM_EXTRA` | Added to every request, for example `{"temperature": 0.2}` |
| `BATONLANE_LLM_TOOLS` | `auto` (default): look things up before asking, if the model can call tools. `off`: never |
| `BATONLANE_LLM_API` | How to reach a model that gets tools. `auto` (default): `/v1/chat/completions`, or `/v1/responses` for OpenAI models that take tools only there. `responses`: the same for a reasoning model that your gateway gives another name. `chat`: never |
| `BATONLANE_LLM_MAX_CALLS` | Calls to the model for one question, default 8 |
| `BATONLANE_LLM_TIMEOUT` | Seconds for one call, default 120. A whole question may take five times as long |
| `BATONLANE_LLM_CONCURRENCY` | People whose question is worked on at the same time, per server, default 16. More wait in a queue that all servers share |
| `BATONLANE_LLM_PER_PERSON` | How many of these places one person can have, on all servers together, default 2 |
| `BATONLANE_ALIVE_SECONDS` | If a server dies, another one takes over its unfinished answers after this many seconds, default 30 |
| `BATONLANE_LLM_MAX_SKILLS` | Skills described in full in one prompt, default 80. With more, the most related are chosen, the next 400 are shown with one short line, and the rest can be searched |
| `SSL_CERT_FILE` | A company CA: `/certs/company-ca.pem` |

**The model should be able to call tools.** Then it reads the skills and the existing workflows before it asks. An
OpenAI-compatible address alone does not promise that. vLLM, for example, needs `--enable-auto-tool-choice` and
`--tool-call-parser`. If tools do not work, Batonlane notices, asks without them, and tries again after ten minutes.

**OpenAI's own reasoning models, such as `gpt-6.2-sol`,** take tools only through the Responses API. Batonlane sees that
by the name. A gateway in between must offer `/v1/responses` too. To set the effort, use
`BATONLANE_LLM_EXTRA='{"reasoning_effort": "low"}'`.

The model is sent the conversation, the draft, and the names and descriptions of skills. With tools, it can also read the
`SKILL.md` of any skill in the catalog and every active workflow. Interviews send no tickets. [Help for workstations](agents.md#batonlanes-own-agent)
does: the ticket, its case, and attached text files the agent opens. Only the owner of a draft can read its conversation, and it is deleted when the workflow is finished.

**Check the model before people use it:**

```sh
docker compose exec server python -m batonlane_server.llm_check --show
```

First it says whether the model can call tools. Then it interviews two made-up employees, played by the same model, and compares the workflows with what these employees really
do: the right skills in the right order, hand-overs, approvals, and a missing skill. It ends with "Good enough" or not, and
an exit code. Use it to compare models and after every change of the prompt. `--runs 5` shows how steady a model is, and
`--file` takes your own employees in the format of
[`llm_check.yaml`](../../server/batonlane_server/llm_check.yaml).

`--hard` is the test to trust more: six employees whose work has branches, ways back, two people who sign one after the other and three
labs at once, and a catalog of 127 made-up skills from 14 departments, with similar names, thin descriptions and outdated ones. Expect it to take
an hour or more with a slow model.

**What has been tried so far.** With no company model at hand, Claude played both sides, separately: one Claude (Sonnet, twice the
smaller Haiku) answered as the model behind the API, another one (Sonnet) used the real page as an employee who knows only their own work. The eleven workflows that came out are in
[`tests/interviews.yaml`](../../tests/interviews.yaml), and `tests/test_interviews.py` runs each of them in every way it can go while
everyone else tries to get around the approvals. That says the page and the rules can carry such work. It does not say how your model asks,
or how real colleagues answer. For that, run `--hard`, and then sit next to three colleagues.

## Teaching the interviewer

How to ask is written down in guides: folders with a `SKILL.md`, like any other skill. The model sees their names and
descriptions, and opens one when it needs it. Built in are `files-and-fields`, `vague-steps`, `hand-over`, `gates-and-rework` and
`change-a-workflow`, in [`guides/`](../../server/batonlane_server/guides/interview).

Add your own without changing the code. Compose mounts `./guides`, or the folder in `BATONLANE_GUIDES_PATH`. Elsewhere,
mount a folder and set `BATONLANE_GUIDES_DIR` to it.

```text
interview/                    # for the interviews on the page
  lab-booking/SKILL.md        # new: what to ask when a step needs the lab
  hand-over/SKILL.md          # has the name of a built-in guide, so it replaces that one
workstation/                  # for questions from agents, see agents.md
  bench-errors/SKILL.md       # new: what the bench's error codes mean
```

Changes count from the next question on. Guides are instructions to the interviewer, so only administrators should be able
to write there. The skills that departments contribute belong in the [catalog](#the-skill-catalog); to the interviewer, those are
information, not instructions. Scripts in a guide are not run.

**Let it look up equipment.** Set `BATONLANE_EQUIPMENT_FILE` to a YAML file with names and descriptions, and the interviewer
can see which equipment exists and whether it has to be booked. Without the setting there is no such tool. With Compose, put
the file into `./guides` and use `/guides/equipment.yaml`. The format is in
[`examples/equipment.yaml`](../../examples/equipment.yaml), **whose equipment is made up**.

## Trying and testing it without a model

There are three levels, and only the last one needs the real model:

| Level | What answers | What it shows |
|---|---|---|
| **1. No model at all** | A fixed list of questions, built in | The whole product: sign-in, catalog, drafts, trial runs, reviews, hand-over |
| **2. Automated tests** | A small fake server that says what the test tells it to | That Batonlane copes with a model: broken JSON, invented skills, errors, timeouts, edits made meanwhile |
| **3. `llm_check`** | The real model, inside your network | Whether this model asks well and gets the workflow right |

Level 1, with made-up people and skills:

```sh
docker compose -f compose.yaml -f compose.demo.yaml up -d --build --wait
```

Open `http://localhost:8080` and sign in as `alice` / `alice-demo` or `bob` / `bob-demo`. The fixed questions are not only
for trying it: they also take over when the model is down, with one click.

Level 2 is part of `pytest`. The tests also start a real OpenLDAP if `slapd` is installed, and a real Active
Directory domain if Samba is installed and they run as root; otherwise those are skipped.

## How the interview works

```mermaid
sequenceDiagram
  participant P as Person
  participant A as Batonlane
  participant M as Model
  P->>A: answer
  A->>A: work out what is still open
  A->>M: rules, skills, draft, open points, conversation
  loop as long as it needs to know something
    M->>A: read a skill, search skills, read workflows, open a guide
    A-->>M: the text
  end
  M-->>A: a question, a suggested answer, and small changes
  A->>A: check every change against the catalog and the graph
  alt a change does not fit
    A->>M: what is wrong, once
  end
  A-->>P: next question, and the updated steps
```

- **Batonlane decides what is still open, not the model.** So a weak model can ask clumsily, but it cannot forget to ask who
  takes a step, or declare a half-finished workflow complete.
- **Every new workflow is asked what changes from run to run,** such as the number of a build. That becomes a field to fill in at the start.
- **Every new workflow is asked about confidential data:** which steps handle it, and where it may be stored. If none do, one
  click settles it.
- **Every question has a suggested answer.** A model that leaves it out is asked for it once. Only the opening question, and
  the list of steps in the fixed questions, have none, because only the person knows.
- **Inputs, approvals, rework and confidential data are settled by the person, not the model.** The model writes down what it
  understood, and the person confirms it. Approvals, ways back and branches are read out from the
  workflow itself, so they confirm what will happen and not what the model says about it. If the model later changes one of them or adds a step, they confirm again.
- **Nothing can be finished while something is open.** That holds without a model too: the fixed questions, or the page
  itself, can decide everything.
- **The interviewer can only read.** It has no shell, no files and no network, and never runs a skill. Skills run when
  people run the workflow. The page shows what it is reading, and afterwards what it looked at.
- **The model never writes the workflow.** It proposes changes. One that names a skill that does not exist, or makes a
  circle, is refused.
- **Every turn sends the whole state.** Nothing depends on the model's memory, so any server and any model can continue.
- **An answer runs in the background.** Closing the page or a slow model loses nothing, and edits made meanwhile are kept.

The code is in [`grill.py`](../../server/batonlane_server/grill.py) (questions, prompt and checks),
[`interviewer.py`](../../server/batonlane_server/interviewer.py) (the interviewer's tools),
[`agent.py`](../../server/batonlane_server/agent.py) (the agent itself, with
[Pydantic AI](https://github.com/pydantic/pydantic-ai)), [`llm.py`](../../server/batonlane_server/llm.py) (the call without
tools) and
[`directory.py`](../../server/batonlane_server/directory.py) (LDAP).
