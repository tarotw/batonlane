# Installing the server

[繁體中文](../zh-TW/install.md) · Next: [connecting agents](agents.md)

Batonlane is one stateless server and one PostgreSQL database. Agents and people reach it over HTTP; the server never
connects to anyone's machine.

- [What you need](#what-you-need)
- [Option A: Docker on one machine](#option-a-docker-on-one-machine)
- [Option B: Kubernetes](#option-b-kubernetes)
- [Tokens](#tokens)
- [Shared equipment, workflows and schedules](#shared-equipment-workflows-and-schedules)
- [Notifications](#notifications)
- [Backup, restore and upgrade](#backup-restore-and-upgrade)
- [Problems](#problems)

## What you need

| For | Requirement |
|---|---|
| The server | Docker with Compose, or a Kubernetes cluster |
| The database | PostgreSQL 15 or later. Compose brings its own |
| Each person's machine | Python 3.9+, and network access to the server |
| Everyone | One DNS name for the server, such as `batonlane.example.com`, with HTTPS |

Use a DNS name from the start, not `localhost` or an IP address. The Codex sandbox lets agents reach a name you
allow, but blocks those two forms.

## Option A: Docker on one machine

**1. Get the code and create the secrets.** `.env` is ignored by git.

```sh
git clone https://github.com/tarotw/batonlane.git && cd batonlane
printf 'BATONLANE_DB_PASSWORD=%s\nBATONLANE_ADMIN_TOKEN=%s\nBATONLANE_PUBLIC_URL=https://batonlane.example.com\n' \
  "$(openssl rand -hex 16)" "$(openssl rand -hex 32)" > .env
chmod 600 .env
```

**2. Start it and check that it answers.**

```sh
docker compose up -d --build --wait
curl -fsS http://127.0.0.1:8080/readyz      # {"ok":true}
```

The tables are created on the first start.

**3. Put HTTPS in front.** Compose publishes the server only on `127.0.0.1:8080`, so other machines cannot reach
it until you add a reverse proxy. With [Caddy](https://caddyserver.com) on the same machine:

```
batonlane.example.com {
    reverse_proxy 127.0.0.1:8080
}
```

The proxy has to let uploads of 30 MB through. nginx takes only 1 MB unless you set `client_max_body_size 30m;`, and Caddy needs nothing.
The limit for one file is `BATONLANE_MAX_FILE_MB`, 25 by default.

Caddy gets a public certificate when the name is reachable from the internet. On an internal network, use your
company's certificate (`tls cert.pem key.pem`). Three paths need no login: `/metrics`, `/install.py` and
`/skill.tar.gz`. Keep the server on an internal network, or block those paths at the proxy.

**4. Open `https://batonlane.example.com`.** You should see the sign-in page. Create a token for it [below](#tokens).

For a trial on a single machine you can skip the proxy and use `http://127.0.0.1:8080`, except with Codex, which
needs a name.

## Option B: Kubernetes

[`deploy/k8s/batonlane.yaml`](../../deploy/k8s/batonlane.yaml) has two server replicas, a Service, an Ingress and one runner.
It passes schema validation but **has not been run on a real cluster yet**.

**1. Build the images and push them to your registry.**

```sh
docker build -f deploy/docker/server.Dockerfile -t registry.example.com/batonlane-server:0.3.0 .
docker build -f deploy/docker/runner.Dockerfile --build-arg AGENT_PACKAGE=@openai/codex \
  -t registry.example.com/batonlane-runner-codex:0.3.0 .
docker push registry.example.com/batonlane-server:0.3.0
docker push registry.example.com/batonlane-runner-codex:0.3.0
```

**2. Provide PostgreSQL 15+.** Use a managed service or an operator; it is not part of the manifest.

**3. Create the secrets.** You get `RUNNER_TOKEN` after the server runs, so start with a placeholder.

```sh
kubectl create namespace batonlane
kubectl -n batonlane create secret generic batonlane \
  --from-literal=DATABASE_URL='postgresql://batonlane:PASSWORD@db.example.com:5432/batonlane' \
  --from-literal=ADMIN_TOKEN="$(openssl rand -hex 32)" \
  --from-literal=RUNNER_TOKEN=placeholder
```

The runner also reads a secret called `batonlane-model-credentials`, which holds the variables its agent needs to reach
a model, for example `OPENAI_API_KEY`.

**4. Edit the manifest:** the two image names, and `batonlane.example.com` in `BATONLANE_PUBLIC_URL` and in the Ingress. Leave
out the runner Deployment if you do not want unattended work.

**5. Apply it.**

```sh
kubectl -n batonlane apply -f deploy/k8s/batonlane.yaml
kubectl -n batonlane rollout status deployment/batonlane-server
```

**6. Give each runner a token of its own** (see below), put it in `RUNNER_TOKEN`, and restart the runner.

The replicas need no leader: they coordinate through the database. Add a NetworkPolicy that lets a runner reach only
Batonlane, its model endpoint and the internal services it needs.

## Tokens

The admin token from `.env` is for issuing other tokens. Do not use it for daily work.

| Scope | Allows | Who gets it |
|---|---|---|
| `work` | Create cases, take tickets, finish them, save workflow drafts | People's agents, and runners |
| `approve` | Approve, send back, answer, retry, skip, cancel, pass workflows, save schedules | People, for the dashboard |
| `admin` | Everything, including tokens and equipment | The administrator |

**Keep `approve` tokens off machines where agents run.** An agent works with the token on its machine. If that token
could approve, the agent could approve its own work.

```sh
. ./.env; BATONLANE=http://127.0.0.1:8080
new_token() {   # name, scopes, projects
  curl -fsS -X POST $BATONLANE/v1/tokens -H "Authorization: Bearer $BATONLANE_ADMIN_TOKEN" \
    -H 'Content-Type: application/json' -d "{\"principal\": \"$1\", \"scopes\": $2, \"projects\": $3}"; echo
}
new_token alice       '["work"]'    '["alpha"]'     # for Alice's agents
new_token alice-lead  '["approve"]' '["alpha"]'     # for Alice in the browser
new_token runner-docs '["work"]'    '["alpha"]'     # for one runner
```

- The answer contains the token once. The database keeps only its hash.
- `projects` limits what the token can see. `["*"]` means all. Work in another project looks as if it did not exist.
- Names use lower-case letters, digits, `.`, `_` and `-`.

To revoke every token of a name:

```sh
curl -fsS -X DELETE $BATONLANE/v1/tokens/alice -H "Authorization: Bearer $BATONLANE_ADMIN_TOKEN"
```

With [LDAP sign-in](builder.md#signing-in-with-ldap) people need no tokens from you: they sign in on the page and connect
their agents themselves. When someone leaves, revoke their name anyway, because connected agents stay valid for up to
90 days. Without LDAP, revoke both of their names.

## Shared equipment, workflows and schedules

**Equipment.** Register anything that only a few tickets may use at once. A step that names an unregistered resource
is refused.

```sh
curl -fsS -X PUT "$BATONLANE/v1/resources/testbed?capacity=2" -H "Authorization: Bearer $BATONLANE_ADMIN_TOKEN"
```

**Workflows.** Someone with a `work` token saves a draft, usually through their agent. They ask for a review on
its page under *Workflows*, and a colleague [passes it](builder.md#for-people). The easier way is to build it there. There is an [example](../../examples/workflows/regression.yaml):

```sh
python3 skill/batonlane-tickets/scripts/batonlane.py workflows --save examples/workflows/regression.yaml
```

**Schedules** create a case from an active workflow. They need an `approve` token:

```sh
curl -fsS -X PUT $BATONLANE/v1/schedules/nightly -H "Authorization: Bearer $APPROVE_TOKEN" \
  -H 'Content-Type: application/json' -d '{"cron": "0 22 * * 1-5", "timezone": "Asia/Taipei",
  "workflow": "regression", "project": "alpha", "title": "Nightly regression", "inputs": {"build": "nightly"}}'
```

If the server was down for several runs, it makes up for one of them, not for all. The dashboard shows the next run
and the last error at `/#/schedules`. This page is not in the menu.

## Notifications

Set `BATONLANE_WEBHOOK_URL`, and the server POSTs JSON whenever a person is needed:

```json
{"kind": "review", "case": "C-3", "ticket": "T-12", "title": "Write the plan",
 "text": "Plan covers 38 cases", "url": "https://batonlane.example.com/#/cases/C-3"}
```

`kind` is `approval`, `review`, `question`, `failed`, `handoff`, `reminder`, `workflow-review` (someone should
review a workflow) or `workflow-decided`. The last two have no `case` and no `ticket`. A failed delivery is repeated with growing pauses,
so a message can arrive twice. Most chat tools expect their own format; put a small converter in between.

## Backup, restore and upgrade

Everything is in PostgreSQL, attached files included.

```sh
docker compose exec -T db pg_dump -U batonlane -Fc batonlane > batonlane-$(date +%F).dump
```

Restore into an empty database, with the server stopped. **`dropdb` deletes the current data.**

```sh
docker compose stop server
docker compose exec -T db dropdb -U batonlane batonlane
docker compose exec -T db createdb -U batonlane batonlane
docker compose exec -T db pg_restore -U batonlane -d batonlane --no-owner < batonlane-2026-01-31.dump
docker compose start server
```

To upgrade, back up first, then:

```sh
git pull && docker compose up -d --build --wait
```

Then ask people to run the installer again, so that their skill matches the server.

## Problems

| You see | Do this |
|---|---|
| `set it in .env` | `.env` is missing or incomplete. Repeat step 1 |
| `password authentication failed` after changing `.env` | The database keeps its first password. Change it there with `ALTER USER`, or put the old one back |
| Other machines cannot connect | Expected without a reverse proxy: the server listens on `127.0.0.1` only |
| `missing or unknown token` | It was mistyped or revoked. Issue a new one |
| A ticket stays `ready` and nobody gets it | No worker offers what it `requires`, it is assigned to someone, or its equipment is in use. `batonlane take T-12` tells you which, except for `requires`, which it skips |
| A schedule does nothing | Read *Last error* at `/#/schedules`. Usually the workflow has no active version |

Logs: `docker compose logs -f server`. Numbers for monitoring: `/metrics`.
