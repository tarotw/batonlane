# What has been verified

[繁體中文](../zh-TW/acceptance.md) · Last updated 2026-12-30. P0 to P4 were checked on 2026-12-23 with version 0.1, on Linux arm64.

| Stage | Check | Result |
|---|---|---|
| **P0** | Lint, tests on PostgreSQL 15 and 17, both images, manifest | All pass locally |
| **P1** | One relay across the real Claude Code, Codex and OpenCode | Pass, with limits below |
| **P1** | How often the skill is used when it should be | 58 of 60, and 0 of 30 when it should not |
| **P2** | Approve, send back, answer and retry without commands | Pass in automated browser tests. No outside person has tried it |
| **P3** | Unattended runner | Image built, `command` mode finished a ticket. **Not run with a real model** |
| **P4** | Kubernetes | Manifest is valid. **Never deployed.** Backup and restore were tried with Docker |
| **P5** | LDAP sign-in, tokens that expire | Pass in tests with a real OpenLDAP and with an Active Directory domain served by Samba, also over TLS. **Not tried with Microsoft's own server** |
| **P5** | Retention | Not started |
| **P6** | Files and other fields | Automated tests pass, with a real browser, the command line, a fake model and an upgrade from the tables before. **Not tried with a real model, in an OpenCode session or with real systems** |
| **P6** | [Guidance for running from OpenCode](opencode.md): web page, `guide`, `/batonlane`, the permission rule | Automated tests pass, with a real browser. Installing, logging in, `/batonlane`, and a first step from start to finish were done once on OpenCode 1.19.6, with answers of the model written beforehand; on 2.7.0 only the menu was seen. **The Windows commands and a real model have not been tried** |
| **P6** | Archiving, restoring and deleting workflows | Automated tests pass, with a real browser, the command line, schedules, and an upgrade of a running server from the version before on main |
| **P6** | Building a workflow on the page, starting it, handing it over | Pass in automated browser tests, with the fixed questions and with a fake model |
| **P6** | The interview with a real model | [Tried with Claude](builder.md#the-language-model) playing the model and the employees, on the real page: 11 workflows built. **Not tried with a company model or with real people.** Run `llm_check --hard` in your network |
| **P6** | Promised results, reviewers, reminders, options, skill versions, suggestions | Pass in automated tests. **Not tried with a real agent or a real chat webhook** |
| **P6** | Compose with LDAP, and the server image | Built, started, and [first steps](quickstart.md) and four [examples](../../examples/README.md) run to the end by a program that types and clicks. **Not with the exact base images:** the Debian package server was out of reach, so the server used `python:3.12` without the `apt-get` line, and the demo directory used Ubuntu 24.04 |
| **P6** | The runner image of version 0.3 | Built, and finished five tickets in a row in a container with OpenCode 1.19.6. The model's answers were written beforehand, and the base image was `node:22`. Found and fixed on the way: OpenCode 1.x writes files to `$PWD`, not to the ticket's folder |
| **P6** | The skill of version 0.3 in OpenCode, over `/v1/responses` | [`relay.py`](../../examples/evaluation/relay.py), with an approval, a step sent back, two ways and a review: 13 of 13 once with 1.19.6 and once with 2.7.0. Claude (Sonnet) played the model. **Not tried with the real GPT-6.2 Sol** |
| **P6** | Moving it into a closed network | The [guide](../zh-TW/handover.md) (Chinese) was followed once: git bundle, images saved and loaded, start, sign-in. With substitute base images, and not in a really closed network |

## P1: the relay

| Step | Person and tool | What happened |
|---|---|---|
| T-1 | Alice, Claude Code 2.1.354 | Asked "what's next", took the ticket, wrote `plan.md`, attached it, finished with a handoff |
| T-2 | Bob, Codex 0.180.0 | Took the next step, read Alice's plan, saw that one case was missing, sent it back |
| T-3 | Carol, OpenCode 1.19.6 | Got the copy of T-1 with the old plan and Bob's reason, added the case, finished |

The history shows the right person and tool for every step. No one passed on anything outside Batonlane.

Limits:

- One operator played all three people, on one machine, in non-interactive mode. Three colleagues have not tried it.
- Bob was told by his user which case the plan had to contain.
- On the test machine Codex's sandbox could not start (Ubuntu restricts user namespaces), so in the relay its commands ran
  outside it. The sandbox settings were checked separately, in a container: Batonlane was reachable, another website and
  writing outside the project were not.
- The skill was installed per project. The installation in the home folder was tested for its files, not with Claude Code.

## P1: does the agent think of the skill?

This was measured when the skill had another name. Codex sees only the names of skills, so the result may differ now.

20 sentences that should lead to the skill and 10 that should not, in Chinese and English, once each per tool. The
sentences are in [trigger-prompts.json](../trigger-prompts.json).

| Tool and model | Should: used | Should not: used |
|---|---|---|
| Claude Code, Opus 5.5 | 19 / 20 | 0 / 10 |
| Codex, GPT-6.3 Astra at low effort | 20 / 20 | 0 / 10 |
| OpenCode, DeepSeek V4.1 Flash | 19 / 20 | 0 / 10 |

The two misses were "the earlier plan missed something, send it back" and "wait for the test run, look again in two
hours", both without any earlier conversation. Each sentence was tried once, so small differences between tools mean
nothing.

## Not tested anywhere

Windows, macOS, a company proxy or certificate, many simultaneous users, and long-term operation.
