# Building workflows on the web page

[繁體中文](../zh-TW/builder.md) · See also: [installing](install.md), [connecting agents](agents.md)

People describe how they work, Batonworks asks about what is missing and finds the skills, and the result is a workflow that
anyone can start and hand over in their own agent.

- [For people](#for-people)
- [Signing in with LDAP](#signing-in-with-ldap)
- [The skill catalog](#the-skill-catalog)
- [The language model](#the-language-model)
- [Trying and testing it without a model](#trying-and-testing-it-without-a-model)
- [How the interview works](#how-the-interview-works)

## For people

1. **Sign in** with your company account.
2. **My agents**: install the skill and connect your agent, once per machine. The command shows a code; you confirm it on
   the page. No token is copied. Your agent may work under your name, but it can never approve.
3. **Workflows → New workflow**: answer the questions. The steps appear next to the conversation, and everything there
   can also be changed by hand. The list *still open* shows what Batonworks will ask about.
4. **Publish**, then **Start**. Say the sentence that the page shows to your agent, for example "Use Batonworks to take T-12".
5. When a step is finished, the next person sees it under *Needs you → Your steps*, with the sentence for their own agent.

For every step, a workflow now records:

| Field in the file | Meaning |
|---|---|
| `skill` | The skill the agent must use. If a colleague does not have it, `batonworks skills --install NAME` gets it |
| `by: person` | Done by hand. The agent tells the user what to do and records the result. Runners skip it |
| `gap` | The skill that is missing. All gaps are listed on the *Skills* page |
| `assignee` | An account, `@starter` (whoever starts the case) or `@anyone` |
| `deliver` | What the next person must find |
| `outputs` | Files or links that must be attached. The step cannot be finished without them |
| `reviewer` | Who approves or reviews: an account, or `@other`, anyone but the person who did it |

**Workflows get better by being used.** Whoever runs one can tell their agent what got in the way. It appears on the
workflow's page, and *Change* starts the conversation with it. Press *Handled* when it is dealt with.

You can publish your own workflow without the `approve` scope. Changing someone else's needs it.

## Signing in with LDAP

Put these in `.env` (Compose) or in the secret `batonworks-settings` (Kubernetes). Values with `$` need single quotes in `.env`.

```sh
BATONWORKS_LDAP_URL=ldaps://ldap.example.com
BATONWORKS_LDAP_CA_FILE=/certs/company-ca.pem            # only for a private CA. Put the file in ./certs
BATONWORKS_LDAP_BIND_DN=cn=batonworks,ou=services,dc=example,dc=com
BATONWORKS_LDAP_BIND_PASSWORD='...'                      # an account that may only read
BATONWORKS_LDAP_BASE_DN=ou=people,dc=example,dc=com
```

**Active Directory** needs one more line, and `BIND_DN` may also be written as `batonworks@corp.example.com`:

```sh
BATONWORKS_LDAP_TYPE=ad
```

Then the account is `sAMAccountName`, the name is `displayName`, disabled accounts are left out, and groups inside groups
count. People can type `alice`, `CORP\alice` or `alice@corp.example.com`. Primary groups such as "Domain Users" are not listed
by the directory, so use `*` in the rules instead.

In other directories the groups come from `memberOf`. Without `memberOf`, set `BATONWORKS_LDAP_GROUP_BASE_DN`; groups inside groups
do not count there. `BATONWORKS_LDAP_USER_ATTR`, `BATONWORKS_LDAP_NAME_ATTR` and `BATONWORKS_LDAP_USER_FILTER` adapt Batonworks to anything else.

**By default everyone who can sign in may work and approve in every project.** To limit that, say what each group may do.
Rules add up, `*` is everyone, and people who fit no rule cannot sign in:

```sh
BATONWORKS_LDAP_ROLES='[{"group": "batonworks-users", "scopes": ["work"], "projects": ["alpha"]},
                  {"group": "batonworks-leads", "scopes": ["approve"], "projects": ["alpha"]}]'
```

| Good to know | |
|---|---|
| Encryption | Use `ldaps://`, or `ldap://` with `BATONWORKS_LDAP_STARTTLS=1`. Certificates are always checked |
| Wrong passwords | After 5 in 5 minutes Batonworks stops asking the directory, so that it does not lock the account |
| Sessions | 12 hours (`BATONWORKS_SESSION_HOURS`). A change of groups counts from the next sign-in |
| Connected agents | 90 days (`BATONWORKS_AGENT_TOKEN_DAYS`). **They are not tied to the directory: when someone leaves, revoke their name** as described in [Tokens](install.md#tokens) |
| Tokens from the administrator | Still work, and are what runners use. Give a runner a name that no person has |

## The skill catalog

Put everyone's skills in one git repository, and Batonworks pulls it every minute:

```sh
BATONWORKS_CATALOG_GIT=https://git.example.com/ai/skills.git
BATONWORKS_CATALOG_GIT_TOKEN='...'       # one that may only read. Not needed for a public repository
BATONWORKS_CATALOG_GIT_REF=main          # a branch or tag. Without it, the default branch
```

Any depth works; each folder with a `SKILL.md` is one skill:

```
skills.git/
  planning/test-planner/SKILL.md      → test-planner, from "planning"
  lab/bench-runner/SKILL.md           → bench-runner, from "lab"
```

- Only `https://` is supported. Most git servers accept any user name with a token; if yours does not, set
  `BATONWORKS_CATALOG_GIT_USER`. For a private CA, set `SSL_CERT_FILE=/certs/company-ca.pem`. `BATONWORKS_CATALOG_SECONDS` sets how often.
- When the repository cannot be reached, the last content stays, and the reason is shown at the bottom of the page.
- A folder works too: Compose mounts `./catalog`, or the folder in `BATONWORKS_CATALOG_PATH`; elsewhere set `BATONWORKS_CATALOG_DIR`. If both
  are set, git wins.
- The team is `metadata.owner` in the front matter, otherwise the first folder.
- **The description decides whether a skill is found.** Say what it does and when to use it, in the words people use.
- Folders that cannot be read, and names used twice, are listed at the bottom of the *Skills* page.
- Everyone who can sign in can read and install these skills.

**Old copies are noticed.** When someone takes a step whose skill is newer in the catalog, or changed on their machine, the
agent says so. `batonworks skills --update NAME` gets the team's version and keeps the old copy in `~/.batonworks/replaced`. Only the
text of `SKILL.md` is compared.

People can also publish a skill from their own machine with `batonworks skills --publish NAME`, or by pasting it on the page.
Then only the `SKILL.md` is shared, so skills with scripts belong in the repository.

## The language model

Any server with an OpenAI-compatible `/chat/completions` works:

```sh
BATONWORKS_LLM_URL=https://llm.example.com/v1
BATONWORKS_LLM_MODEL=name-of-the-model
BATONWORKS_LLM_API_KEY='...'
```

| Setting | Use |
|---|---|
| `BATONWORKS_LLM_FORMAT` | How to ask for JSON: `json_object` (default), `json_schema`, or `none` if the server refuses both |
| `BATONWORKS_LLM_HEADERS` | More headers as JSON, for a gateway with its own: `{"X-Api-Key": "..."}` |
| `BATONWORKS_LLM_EXTRA` | Added to every request, for example `{"temperature": 0.2}` |
| `BATONWORKS_LLM_TIMEOUT` | Seconds for one answer, default 120 |
| `BATONWORKS_LLM_CONCURRENCY` | Answers at the same time per server, default 4 |
| `BATONWORKS_LLM_MAX_SKILLS` | Skills described in one prompt, default 80. With more, the most related are chosen |
| `SSL_CERT_FILE` | A company CA: `/certs/company-ca.pem` |

The model is sent the conversation, the draft, and the names and descriptions of skills. It is not sent tickets, files or
the text of skills. Only the owner of a draft can read its conversation, and it is deleted when the workflow is published.

**Check the model before people use it:**

```sh
docker compose exec server python -m batonworks_server.llm_check --show
```

It interviews two made-up employees, played by the same model, and compares the workflows with what these employees really
do: the right skills in the right order, hand-overs, approvals, and a missing skill. It ends with "Good enough" or not, and
an exit code. Use it to compare models and after every change of the prompt. `--runs 5` shows how steady a model is, and
`--file` takes your own employees in the format of
[`llm_check.yaml`](../../server/batonworks_server/llm_check.yaml).

## Trying and testing it without a model

There are three levels, and only the last one needs the real model:

| Level | What answers | What it shows |
|---|---|---|
| **1. No model at all** | A fixed list of questions, built in | The whole product: sign-in, catalog, drafts, publishing, hand-over |
| **2. Automated tests** | A small fake server that says what the test tells it to | That Batonworks copes with a model: broken JSON, invented skills, errors, timeouts, edits made meanwhile |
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
  participant A as Batonworks
  participant M as Model
  P->>A: answer
  A->>A: work out what is still open
  A->>M: rules, skills, draft, open points, conversation
  M-->>A: a question, options, and small changes
  A->>A: check every change against the catalog and the graph
  alt a change does not fit
    A->>M: what is wrong, once
  end
  A-->>P: next question, and the updated steps
```

- **Batonworks decides what is still open, not the model.** So a weak model can ask clumsily, but it cannot forget to ask who
  takes a step, or declare a half-finished workflow complete.
- **The model never writes the workflow.** It proposes changes. One that names a skill that does not exist, or makes a
  circle, is refused.
- **Every turn sends the whole state.** Nothing depends on the model's memory, so any server and any model can continue.
- **An answer runs in the background.** Closing the page or a slow model loses nothing, and edits made meanwhile are kept.

The code is in [`grill.py`](../../server/batonworks_server/grill.py) (questions, prompt and checks),
[`llm.py`](../../server/batonworks_server/llm.py) (the one HTTP call) and
[`directory.py`](../../server/batonworks_server/directory.py) (LDAP).
