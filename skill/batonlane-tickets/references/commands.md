# Commands

`batonlane` stands for `python3 <skill directory>/scripts/batonlane.py`. Put `--json` before the command for the raw answer.
Durations look like `30m`, `2h`, `1d`. If you hold more than one ticket, name it with `-t T-12`.

| Command | What it does |
|---|---|
| `guide` | For a new user: what waits for them, which workflows they can start, and what they can say |
| `start WORKFLOW [name=value ...] [--title T] [--project P]` | Start a workflow and take its first step. A file: `name=@path`, or a link |
| `next [--case C-3] [--can a,b] [--hold 4h] [--wait 25]` | Take the next ticket you can do |
| `take T-12 [--takeover]` | Take one ticket. `--takeover` moves your own running ticket here from another machine |
| `show [T-12 or C-3] [--full]` | Ticket and case. Without an id: the ticket you hold |
| `list [--mine] [--state ready,failed] [--cases]` | Tickets or cases |
| `note "text"` | Save a finding |
| `renew` | Keep the ticket longer |
| `attach FILE [--name N]`, `attach --uri URL --name N` | Attach a file (up to 25 MiB, unless the server says otherwise), or a link |
| `fill name=value [name=@path ...]` | Enter what the user gave for the fields of this step. Again with the same name for several files, or to correct it |
| `fetch A-7 [-o path]` | Download a file into the current folder, under its own name. An existing file is kept |
| `done -f handoff.json`, `done --summary "text"` | Finish. May say once what the next step would miss; the second time it finishes. Then says who goes on |
| `done ... --result "passed"` | For a step that lists results: how it turned out. It decides what comes next |
| `ask "question" [--option "A" --option "B"]` | Park until a person answers. Options become buttons, up to 6 |
| `consult "question" [-t T-12]` | Ask Batonlane's agent. Without `-t`: about the ticket you hold, if it is one. It needs a language model on the server |
| `consult --more Q-3` | The answer, if it took longer than 90 seconds |
| `suggest "text" [-t T-12]` | Tell the owner of the workflow what to improve. Also works on a finished ticket |
| `release "text" [--after 2h] [--to bob]` | Give back unfinished |
| `rework T-9 "reason"` | Send the case back to an earlier step |
| `fail "reason" [--final]` | Report a failure |
| `new "title" --workflow W --input k=v [--goal G] [--project P] [--ref R]` | Create a case from a workflow |
| `new "title" --steps steps.json` | Create a case from your own steps |
| `add C-3 "title" [--needs T-1,T-2] [--requires x] [--to bob] [--instructions I]` | Add a ticket to a case |
| `workflows [--show NAME] [--save FILE]` | List, print or save workflows |
| `skills` | The team's skills. `[x]` is installed here, `[!]` is installed but differs from the team's |
| `skills --install NAME` | Install one from the shared folder. An existing skill is never replaced |
| `skills --update NAME` | Replace your copy with the team's. The old one is kept in `~/.batonlane/replaced` |
| `skills --publish NAME[,NAME]` | Share the `SKILL.md` of a skill on this machine. Everyone can read it |
| `login [--url URL] [--can a,b] [--wait 100]` | Connect. The user confirms a code in the browser |
| `login --url URL --ask-token` | Connect with a token from the administrator |
| `whoami` | Who you are and what you hold |
