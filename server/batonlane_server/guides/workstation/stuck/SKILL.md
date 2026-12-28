---
name: stuck
description: What to advise when something fails, gives a strange result, or was tried several times. Open it when the question describes an error.
---

1. Read the notes and earlier attempts on the ticket first. Never advise what was already tried there.
2. Read the skill of the step. Most failures are an input that the skill needs and that is missing or has another form.
3. Look at what the step before left behind: its handoff, its risks, and the end of an attached log.
4. Decide which of these it is, and say how you know:
   - The input is wrong: propose `rework` to the step that made it, not to the step that noticed it.
   - The tool or machine is busy or down for now: propose `release` with what to check later.
   - A choice that belongs to a person: propose `ask`, with a question they can answer without opening anything.
   - It cannot work at all: propose `fail`, with the reason.
5. If the same thing failed twice in the same way, do not advise a third try.
