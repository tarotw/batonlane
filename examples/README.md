# Examples

[繁體中文](README.zh-TW.md) · New here? Begin with [first steps](../docs/en/quickstart.md). It also defines the commands `alice`
and `bob` used below.

| Workflow | What it shows | Steps |
|---|---|---|
| [first-relay](workflows/first-relay.yaml) | A handoff with a file, and a review by someone else | draft → improve |
| [bug-fix](workflows/bug-fix.yaml) | Sending work back with a reason | reproduce → fix → check |
| [release](workflows/release.yaml) | Steps side by side, a question with buttons, an approval, a step done by hand | notes + tests + docs → publish |
| [disk-report](workflows/disk-report.yaml) | A script as an unattended worker, without AI | measure → judge |
| [spec-check](workflows/spec-check.yaml) | A file and a choice at the start, a log and a number at a step | limits → measure → judge |
| [regression](workflows/regression.yaml) | A longer test cycle that needs a worker with a certain ability | plan → cases → run → report |
| [build-check](workflows/build-check.yaml) | Every step [on the web page](../docs/en/web-steps.md), with three made-up systems. Needs a language model | run → triage → report |

[`skills/`](skills) holds the made-up team skills that you see on the *Skills* page of the demo.
[`equipment.yaml`](equipment.yaml) is a made-up list of equipment. It shows the format of the file that
[lets the interviewer look up equipment](../docs/en/builder.md#teaching-the-interviewer).
[`connections.yaml`](connections.yaml) and [`made_up_systems.py`](made_up_systems.py) are the systems that steps on the web page use in the demo.
[`pydantic_ai_steps.py`](pydantic_ai_steps.py) shows the library behind Batonlane's agent in seven small steps, without a model.

## Use one

```sh
alice workflows --save examples/workflows/bug-fix.yaml
```

Then ask Bob for the review on the page under *Workflows → bug-fix*, and pass it in his window under *Review*. From there on you can type the commands, or say the sentence
to your agent. To make your own, copy a file, change `name`, and save it. All fields are explained in
[building workflows](../docs/en/builder.md#for-people).

## bug-fix: sending work back

| Who | Type | Or say to your agent |
|---|---|---|
| Alice | `alice start bug-fix issue="the export is empty"` | "Use Batonlane to start bug-fix. The export is empty." |
| Alice | Finish *reproduce*, take the next with `alice next`, finish *fix* | "Do it, then go on with the next step" |
| Bob | `bob next`, then `bob rework T-4 "Still empty with one entry"` | "It still fails with one entry. Send it back to the fix." |
| Alice | `alice next` | "What should I work on next?" |

Use the number of your own *fix* ticket instead of `T-4`. Alice gets a new copy of the step, with Bob's reason and her earlier
version. The old ticket stays in the history. `fix` wants a link called `change`:
`alice attach --uri https://example.com/pull/7 --name change`.

## release: side by side, with an approval

1. `alice start release version=1.4` gives Alice the release notes. `bob next` gives Bob the tests at the same time.
2. A test fails, and Bob does not want to decide that alone. The answers become buttons under *Review*:

   ```sh
   bob ask "One test fails. What now?" --option "Fix it first" --option "Release anyway"
   ```

3. After the answer, `bob next` gives him the same ticket again, with the answer in it.
4. When all three steps are done, *Publish* waits under *Review*. Until a person presses **Approve**, nobody can take it, and
   no agent can approve it.
5. *Publish* is marked `by: person`. An agent that takes it tells you what to do, and writes down what you report.

## disk-report: a script as a worker

Not every step needs an agent. A runner takes the tickets that its script can do. Save the workflow and let Bob pass it, then:

```sh
alice start disk-report       # "its first step is not yours to take now": it needs a worker that offers `script`
```

Give the runner its own token and start it in the `batonlane` folder:

```sh
. ./.env
TOKEN=$(curl -fsS -X POST http://localhost:8080/v1/tokens -H "Authorization: Bearer $BATONLANE_ADMIN_TOKEN" \
  -H 'Content-Type: application/json' -d '{"principal": "script-runner", "scopes": ["work"], "projects": ["default"]}' \
  | python3 -c 'import json, sys; print(json.load(sys.stdin)["token"])')

BATONLANE_URL=http://localhost:8080 BATONLANE_TOKEN=$TOKEN BATONLANE_AGENT=command BATONLANE_CAPABILITIES=script \
  BATONLANE_WORKDIR=/tmp/batonlane-work BATONLANE_COMMAND="sh $PWD/examples/unattended/disk-report.sh" python3 runner/batonlane_runner.py
```

It takes the waiting ticket at once, and then waits for more. Stop it with Ctrl+C.
`alice next` now gives Alice the numbers.

[`disk-report.sh`](unattended/disk-report.sh) is the whole worker: do something, `attach` the result, end with `done` or `fail`.
Replace `df -h` with your own program. A script of your own can run like this on your machine; a runner that starts an *agent*
belongs [in a container](../docs/en/agents.md#6-unattended-workers).

## What was tried

All workflows here except `regression`, `build-check` and `spec-check` were run from start to end on the Docker demo, by a program that typed the commands
and clicked the buttons. The sentences for the agent were not tried with a real agent.
`build-check` runs in the automated tests, with a made-up model.
