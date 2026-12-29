# Cases and workflows

## A one-off case

Write the steps to a file and run `batonlane new "title" --goal "..." --steps steps.json`:

```json
[
  {"key": "plan", "title": "Write the test plan", "instructions": "..."},
  {"key": "run", "title": "Run the suite", "needs": ["plan"], "requires": ["lab"],
   "resources": ["testbed"], "gate": {"before": true}}
]
```

- `needs`: steps that must be finished first. Steps without a link between them can run in parallel.
- `requires`: what a worker must be able to do. Only workers that say `--can lab` get it from `next`.
- `resources`: shared equipment with a limited number of slots. An administrator registers it first.
- `outputs`: names of files or links that must be attached before the step can be finished. `*` stands for anything.
- `approvers`, `reviewers`: who decides before the step starts, and about its result. Each one in the list has to agree, in that order.
  `"ann, ben"` in one entry means either of them, `"@other"` anyone but the person who did the step.
- `results`: how a step can turn out. A later step with `"only_if": {"step": "run", "results": ["failed"]}` is left out otherwise.
- `rework`: known ways back, such as `[{"to": "plan", "when": "the plan missed something"}]`.
- `gate.before`: a person approves before it starts. Use it for anything that touches equipment, money
  or people outside the team. `gate.after`: a person reviews the result.

Show the user the steps before you create the case.

## Turning how someone works into a workflow

The easiest way is the web page: under *Workflows*, *New workflow* interviews the user and shows the steps next to
the conversation. Do it here if the user prefers to stay in this tool.

Interview the user. Ask one question at a time, and look things up instead of asking when you can.

1. What starts this work, and what do you have in hand at that moment?
2. What do you do first, and what does it produce? Repeat for each step until the work is finished.
3. For each step: who does it, and with which skill? `batonlane skills` lists the team's skills. Put its exact name in
   `skill`. If there is none, set `by: person` and describe the missing skill in `gap`.
   When someone else goes on, write what they must find in `deliver`.
4. Where do you stop and look before going on? Those are gates.
5. What goes wrong most often, and which step do you go back to? Put it in `rework` of the
   step where it is noticed. If something else is done depending on how a step ends, list its `results`, and use `only_if`.
6. How do you know the whole thing is finished?

Then write the file, read it back to the user in plain words, and save it with
`batonlane workflows --save file.yaml`. It is stored as a draft that only its author sees. On its
page in Batonlane they can try it and ask a colleague to pass it. You cannot open it to others.

```yaml
name: regression
description: Regression for a new build
inputs: [build]
steps:
  - key: plan
    title: Plan the regression for {{build}}
    instructions: Compare {{build}} with the last tested build. List what changed.
    skill: test-planner          # from `batonlane skills`
    assignee: "@starter"         # whoever starts it. Or "@anyone", or an account name
    deliver: The plan as a file, and the number of test cases
    outputs: [test-plan.md]      # `done` is refused until this is attached
    gate: {after: true}
    reviewers: ["@other"]        # not whoever wrote the plan. Or account names, in order
  - key: run
    title: Run the suite on {{build}}
    needs: [plan]
    by: person                   # done by hand
    gap: A skill that starts the suite on the test bench
    assignee: bob
    requires: [lab]
    resources: [testbed]
```
