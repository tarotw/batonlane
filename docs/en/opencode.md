# Running workflows from OpenCode

[繁體中文](../zh-TW/opencode.md) · See also: [doing steps on the web page](web-steps.md), [connecting agents](agents.md)

For the people who use it every day. The page *Use your own agent* in Batonlane says the same, with the address of your
server filled in.

**When do you need this?** When the skill of a step runs scripts, or needs files and tools on your computer. Otherwise you can
also [work on the web page](web-steps.md) and install nothing. The same work can change hands between the two.

## Set it up once

1. **Install the skill.** In a terminal on your computer, with Python 3.9 or newer:

   ```sh
   curl -fsSL https://batonlane.example.com/install.py | python3 -
   ```

   On Windows, in PowerShell (nobody has tried it on Windows yet):

   ```powershell
   irm https://batonlane.example.com/install.py -OutFile install.py; python install.py
   ```

2. **Connect your account.** The command shows a link and a code. Open the link, compare the code, and confirm:

   ```sh
   python3 ~/.agents/skills/batonlane-tickets/scripts/batonlane.py login --url https://batonlane.example.com
   ```

3. **Start a new OpenCode session** and type `/batonlane`. It shows what waits for you, which workflows you can start, and
   what you can say. It has to be a new session, because skills and commands are read when it starts.

You may skip step 2: type `/batonlane`, and the agent starts the login itself and gives you the link and the code.

## From start to finish

Open OpenCode in the folder with the files for your work.

| | What you do | What the agent does |
|---|---|---|
| 1. Start | "Use Batonlane to start the workflow spec-check, build: B7, spec: ./B7-spec.pdf" | Uploads the file and takes the first step. It asks for what is missing |
| 2. Work | Answer its questions, watch | Reads what earlier steps left, uses the skill of this step, attaches the results |
| 3. Finish | "Done. Show me the handoff first" | Writes the handoff, ends the step once you agree, and says **who goes on** |
| 4. Next | If it is you, say "go on". If it is a colleague, you are finished | Takes the next step, or says who you wait for |
| 5. Review | The reviewer passes it or sends it back on the web page, under *Review* | An agent cannot approve. It only gives you the link |

You need not remember the sentence. Open the workflow on the web page and unfold *Run it from OpenCode or another agent of your
own*: what you fill in becomes a sentence to copy. Steps that colleagues hand to you have one on *Home*, or just ask
"What should I work on next?"

While you work:

| What you want | What you say |
|---|---|
| Give it a file | "The log is in ./logs/run1.txt" |
| You are stuck | "Ask Batonlane what to do about this error" |
| Someone else has to decide | "Ask my manager which version to test" |
| Hand it to a colleague | "Hand this step to bob" |
| It takes hours | "Look at the result again in two hours" |
| An earlier step was wrong | "The plan misses a case. Send it back" |
| You closed the session | In a new one: "Go on with T-12" |

**To the web page:** press *Bring it here* on the step. **Back again:** tell your agent "take over T-12". Files and records come
along, the conversation does not.

## Problems

| What you see | What to do |
|---|---|
| No `batonlane` when you type `/` | Do step 1 again, then start a new session. The installer says where it put the command. It never replaces a command of that name that you wrote |
| `not logged in` | Do step 2 again. A connection lasts 90 days |
| The agent does not use Batonlane | Start a new session and say "Use the batonlane-tickets skill" |
| `Nothing to do right now` | An earlier step is not finished, or waits for a person. *Runs* on the web page shows which |
| `you no longer hold T-12` | Someone else has the step, or you took it over elsewhere |
| You have to confirm every command | `permission.bash` is `ask` in your settings. Allow this one script, as below |

```json
{"permission": {"bash": {
  "*": "ask",
  "python3 *batonlane-tickets/scripts/batonlane.py *": "allow"
}}}
```

In OpenCode 1.x the last rule that fits counts, so `*` comes first.

**What was tried:** installing, `/batonlane`, starting a workflow, attaching, finishing and the permission above, on OpenCode
1.19.6, with answers of the model that were written beforehand. On 2.7.0 only that `/batonlane` is in the menu. Whether a real
model guides people well has not been tried.
