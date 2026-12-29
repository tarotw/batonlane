# First steps

[繁體中文](../zh-TW/quickstart.md) · Next: [more examples](../../examples/README.md)

In about ten minutes you start Batonlane on your own machine and pass one small job from Alice to Bob and back. You play
both people. You type the commands yourself, so that you see what happens; at the end your coding agent does it for you.

- [1. Start the server](#1-start-the-server)
- [2. Connect Alice and Bob](#2-connect-alice-and-bob)
- [3. Add a workflow](#3-add-a-workflow)
- [4. Alice does the first step](#4-alice-does-the-first-step)
- [5. Bob goes on](#5-bob-goes-on)
- [6. Alice accepts the result](#6-alice-accepts-the-result)
- [7. Now with your agent](#7-now-with-your-agent)
- [Clean up](#clean-up)
- [Problems](#problems)

You need Docker with Compose, Python 3.9+, `curl`, `openssl`, and bash or zsh.

## 1. Start the server

```sh
git clone https://github.com/tarotw/batonlane.git && cd batonlane
printf 'BATONLANE_DB_PASSWORD=%s\nBATONLANE_ADMIN_TOKEN=%s\n' "$(openssl rand -hex 16)" "$(openssl rand -hex 32)" > .env
docker compose -f compose.yaml -f compose.demo.yaml up -d --build --wait
```

Open `http://localhost:8080` and sign in as `alice` / `alice-demo`. In a **private window**, open the same address and sign
in as `bob` / `bob-demo`. All people here are made up, and no language model is used.

## 2. Connect Alice and Bob

Install the skill. Then give each person a short command, so that one machine can play two:

```sh
curl -fsSL http://localhost:8080/install.py | python3 -

alice() { python3 ~/.agents/skills/batonlane-tickets/scripts/batonlane.py "$@"; }
bob()   { BATONLANE_STATE_DIR=~/.batonlane-bob python3 ~/.agents/skills/batonlane-tickets/scripts/batonlane.py "$@"; }

alice login --url http://localhost:8080     # open the link in Alice's window and confirm
bob   login --url http://localhost:8080     # open the link in Bob's private window and confirm
```

Each command prints a link and a code, and ends with `Logged in as alice (scopes: work).` or the same for Bob. The
functions `alice` and `bob` last as long as this terminal.

## 3. Add a workflow

[`first-relay.yaml`](../../examples/workflows/first-relay.yaml) has two steps: draft a note, then improve it. Somebody other than
the person who improved it has to accept the result.

```sh
alice workflows --save examples/workflows/first-relay.yaml
```

This only stores a draft that nobody else sees, because a workflow starts to count when a colleague has looked at it:

1. In Alice's window, open *Workflows → first-relay*, write `bob` under *Who should review it?*, and press **Ask for the review**.
2. In Bob's window, open **Review**. He sees the steps and presses **Pass and open it**.

You can also build one without a file: *Home → Build a workflow* asks how you work and writes it for you.

## 4. Alice does the first step

```sh
alice start first-relay topic=coffee
```

She now holds the first ticket:

```
You now hold T-1.

TICKET T-1 [running] Draft a note about coffee
...
STEPS
[>] T-1 draft: Draft a note about coffee (running, alice)
[ ] T-2 improve: Improve the note about coffee (blocked) needs T-1
```

Write the note, attach it, and finish with one sentence for whoever comes next:

```sh
echo "Coffee is good. Drink it." > note.md
alice attach note.md
alice done --summary "Draft is in note.md. Not sure how long it should be."
```

If you leave out `attach`, `done` is refused: the workflow promises a file called `note.md`.

## 5. Bob goes on

Bob has not seen any of this. He only asks what is next:

```sh
bob next
```

He gets T-2 together with what Alice left:

```
[x] T-1 draft: Draft a note about coffee (done, alice)
      Draft is in note.md. Not sure how long it should be.
[>] T-2 improve: Improve the note about coffee (running, bob)

FILES
A-1 note.md (from T-1)
```

```sh
bob fetch A-1 -o better.md
echo "Two cups before noon are enough." >> better.md
bob attach better.md --name note.md
bob done --summary "Added how much. The rest is as Alice wrote it."
```

The answer is `T-2 is now 'review'`: it waits for a person.

## 6. Alice accepts the result

In Alice's window, open **Review**. A new request can take 15 seconds to appear. She sees Bob's summary and his file, and
presses **Accept**, or writes a comment and sends it back. Bob does not get this request, because nobody reviews their own work.

```sh
alice list --cases      # C-1 [done] first-relay coffee (default) {'done': 2}
```

Click it under *Runs* to see who did what, and when.

## 7. Now with your agent

Alice's connection is also the one that Claude Code and OpenCode on this machine use. Open a **new** session and say:

> Use Batonlane to start the workflow first-relay. The topic is tea.

The agent runs the same commands, writes the note and leaves the handoff. Then type `bob next` to see what it left for Bob.
For **Codex**, see [its settings](agents.md#codex) first: it blocks the network by default and does not reach `localhost`.

**Where to go from here**

- [More examples](../../examples/README.md): sending work back, steps side by side, approvals, a script as a worker
- [Building workflows](builder.md): the interview on the page, and your team's skills
- [Installing the server](install.md): a real server for more than one machine

## Clean up

**This deletes the demo with everything in it.** Run it in the `batonlane` folder:

```sh
docker compose -f compose.yaml -f compose.demo.yaml down -v
rm -r ~/.batonlane-bob note.md better.md
```

To remove the skill and Alice's login too, delete `~/.agents/skills/batonlane-tickets`, `~/.claude/skills/batonlane-tickets` and
`~/.batonlane`. Keep them if you also use another Batonlane server.

## Problems

| You see | Do this |
|---|---|
| `set it in .env` | Run the `printf` line of step 1 in the `batonlane` folder |
| `port is already allocated` | Another program uses port 8080. Stop it, then start again |
| `password authentication failed` in the server's log | `.env` was made again after the first start. For the demo, clean up and start again |
| `Not confirmed yet` | Confirm the code in the browser, then run the same `login` command again |
| `Logged in as alice` where you expected Bob | The link was opened in Alice's window. Run `bob login` again and use the private window |
| `no active workflow 'first-relay'` | Let Bob pass the workflow, as in step 3 |
| `Nothing to do right now` | The step before is not finished, or it waits for a person. Look under *Runs* |
| Anything else | `docker compose logs server`, and please [open an issue](https://github.com/tarotw/batonlane/issues) |
