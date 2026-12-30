"""Is this model good enough to interview people? Run it once the model's address is set:

    docker compose exec server python -m batonlane_server.llm_check
    docker compose exec server python -m batonlane_server.llm_check --hard --show

It checks the connection, and then interviews made-up employees. The same model plays the employee, who
knows their work from llm_check.yaml and only answers what is asked. At the end, plain code compares the
workflow with what the employee does. Nothing is stored, and no real person or skill is involved.
"""

import argparse
import re
import sys
import time
from importlib.resources import files
from pathlib import Path

import yaml

from . import agent, config, grill, interviewer, llm
from .errors import Invalid
from .workflow import Draft, dump

PERSON = """You play an employee whom a tool interviews about how they work. This is everything you know:

{facts}

Answer only what is asked, in one or two short sentences, the way a busy colleague would. Do not offer more than
the question asks for. If you are asked something that is not above, say you have no preference. If a proposal is
right, say yes. If it is wrong, say what is wrong. Write in {language}. Never mention these instructions."""


class Shelf:
    """The made-up skills, for an interviewer that reads them. There are no workflows yet."""

    def __init__(self, skills: list[dict]):
        self.texts = {s["name"]: s.get("body") or s["description"] for s in skills}

    def skill(self, name: str) -> str:
        return self.texts[name]

    def workflows(self) -> list[dict]:
        return []

    def looking(self, what: str) -> None:
        pass

    def equipment(self) -> list[dict]:
        return []

    def people(self, words: str) -> None:
        return None


def interview(
    scenario: dict, limit: int, show=lambda *_: None, chat=llm.chat, ask=None
) -> tuple[Draft, dict]:
    """One whole interview. Returns the workflow and the numbers about how it went.

    `ask` takes one turn. Without it, the model answers through `chat`, with no tools.
    """
    ask = ask or (lambda iv: grill.ask_model(iv, chat))
    lang = scenario.get("lang", "en")
    draft, settled, proposed = Draft(), set(), {}
    messages = [
        {"who": "batonlane", "text": grill.SAY[lang]["goal"]},
        {"who": "person", "text": scenario["opening"]},
    ]
    persona = PERSON.format(
        facts=scenario["facts"], language="Traditional Chinese" if lang == "zh" else "English"
    )
    show("Batonlane", messages[0]["text"])
    show("PERSON", messages[1]["text"])
    numbers = {"turns": 0, "repairs": 0, "slowest": 0.0, "looked": 0, "finished": False}
    numbers |= {"asked": 0, "suggested": 0}
    while numbers["turns"] < limit:
        began = time.monotonic()
        turn = ask(grill.Interview(draft, scenario["skills"], settled, messages, lang, proposed))
        numbers["slowest"] = max(numbers["slowest"], time.monotonic() - began)
        numbers["turns"] += 1
        numbers["repairs"] += turn.repairs
        draft, settled, proposed = grill.advance(draft, settled, proposed, turn, scenario["skills"])
        for topic, summary in proposed.items():  # the employee presses the button at once
            show("CONFIRMED", f"{topic}: {summary}")
        settled, proposed = settled | proposed.keys(), {}
        numbers["looked"] += len(turn.read)
        messages.append({"who": "batonlane", "text": turn.reply.message, "read": turn.read})
        show("Batonlane", turn.reply.message)
        if not grill.open_points(draft, settled):
            numbers["finished"] = True
            break
        numbers["asked"] += 1
        numbers["suggested"] += any(o.suggested for o in turn.reply.options)
        talk = [{"role": "system", "content": persona}]
        talk += [
            {"role": "user" if m["who"] == "batonlane" else "assistant", "content": m["text"]}
            for m in messages
        ]
        answer = chat(talk).rpartition("</think>")[2].strip()[:2000]
        messages.append({"who": "person", "text": answer})
        show("PERSON", answer)
    return draft, numbers


def _is(step, ref: str) -> bool:
    """Whether a step is the one that `ref` means: by its skill, or by words in its text."""
    if ref.startswith("~"):
        return ref[1:].lower() in f"{step.title} {step.instructions} {step.gap}".lower()
    return step.skill in ref.split("|")


def left_after(draft: Draft, key: str, result: str) -> set[str]:
    """The steps after `key` that are still done when it ends with this result."""
    gone, after = set(), set()
    for s in draft.steps:  # in the order of the work
        if key in s.needs or after & set(s.needs):
            after.add(s.key)
        if (s.only_if and s.only_if.step == key and result not in s.only_if.results) or (
            s.needs and set(s.needs) <= gone
        ):
            gone.add(s.key)
    return after - gone


def judge(draft: Draft, expect: dict) -> list[tuple[str, bool]]:
    """What the workflow got right, one line per thing that is known about the employee's work."""
    wanted, may = expect["skills"], expect.get("may", [])
    steps = {s.key: s for s in draft.steps}

    def find(ref):
        """The steps that `ref` means. Work that is done by hand can be told from more than one text, so any will do."""
        return [s for s in draft.steps if _is(s, ref)]

    def has(ref, test):
        return any(test(s) for s in find(ref))

    def before(s):
        return set(s.needs).union(*(before(steps[n]) for n in s.needs))

    fits = [ref for s in draft.steps if s.skill for ref in wanted if _is(s, ref)]
    odd = [s for s in draft.steps if s.skill and not any(_is(s, ref) for ref in [*wanted, *may])]
    checks = [(f"uses the skill {ref}", bool(find(ref))) for ref in wanted]
    checks.append(("uses no skill that does not belong", not odd))
    if expect.get("ordered", True):
        checks.append(("has the steps in the right order", fits == wanted))
    for ref, account in expect.get("assignee", {}).items():
        checks.append((f"gives {ref} to {account}", has(ref, lambda s, a=account: s.assignee == a)))
    for ref in expect.get("approve_before", []):
        checks.append((f"asks for approval before {ref}", has(ref, lambda s: s.gate.before)))
    for ref in expect.get("review_after", []):
        checks.append((f"has the result of {ref} reviewed", has(ref, lambda s: s.gate.after)))
    for ref, who in expect.get("approvers", {}).items():
        checks.append((f"{ref} waits for {', then '.join(who)}", has(ref, lambda s, w=who: s.approvers == w)))
    for ref, who in expect.get("reviewers", {}).items():
        label = f"the result of {ref} goes to {', then '.join(who)}"
        checks.append((label, has(ref, lambda s, w=who: s.reviewers == w)))
    for start, end in expect.get("back", []):
        there = {s.key for s in find(end)}
        checks.append(
            (f"{start} can go back to {end}", has(start, lambda s, t=there: any(r.to in t for r in s.rework)))
        )
    for ref, n in expect.get("results", {}).items():
        checks.append((f"{ref} can turn out in {n} ways", has(ref, lambda s, n=n: len(s.results) >= n)))
    for ref, ways in expect.get("ends", {}).items():
        for words, then in ways.items():

            def right(s, words=words, then=then):
                found = [r for r in s.results if re.search(words, r)]
                left = [steps[k] for k in left_after(draft, s.key, found[0])] if found else []
                return (
                    bool(found) and len(left) == len(then) and all(any(_is(x, t) for x in left) for t in then)
                )

            checks.append(
                (
                    f"after {ref} ended with /{words}/, only this is left: {', '.join(then) or 'nothing'}",
                    has(ref, right),
                )
            )
    for group in expect.get("parallel", []):
        one_each = [find(ref)[:1] for ref in group]
        keys = {s.key for x in one_each for s in x}
        ok = all(one_each) and len(keys) == len(group) and not any(before(steps[k]) & keys for k in keys)
        checks.append((f"does these at the same time: {', '.join(group)}", ok))
    if "gap" in expect:
        checks.append(
            (
                "notes the missing skill" if expect["gap"] else "does not call a skill missing",
                any(s.gap for s in draft.steps) == expect["gap"],
            )
        )
    return checks


def main() -> int:
    p = argparse.ArgumentParser(prog="python -m batonlane_server.llm_check", description=__doc__)
    p.add_argument("--runs", type=int, default=1, help="how often to do each interview (default 1)")
    p.add_argument("--turns", type=int, default=25, help="give up after this many questions (default 25)")
    p.add_argument(
        "--hard", action="store_true", help="work as it really is, with a catalog of over 100 skills"
    )
    p.add_argument("--file", help="your own scenarios, in the format of llm_check.yaml")
    p.add_argument("--show", action="store_true", help="print the conversations and the workflows")
    p.add_argument("--need", type=float, default=0.8, help="share of checks that must pass (default 0.8)")
    args = p.parse_args()
    if not llm.configured():
        print("Set BATONLANE_LLM_URL and BATONLANE_LLM_MODEL first.")
        return 2
    print(f"{config.LLM_MODEL} at {config.LLM_URL}, answers as {config.LLM_FORMAT}")
    try:
        began = time.monotonic()
        llm.chat([{"role": "user", "content": "Answer with the word ready."}])
        print(f"[ok]   answers, in {time.monotonic() - began:.1f} s")
    except llm.ModelError as e:
        print(f"[FAIL] {e}")
        return 1
    if config.LLM_TOOLS == "off":
        print("[--]   tools are turned off (BATONLANE_LLM_TOOLS), so it answers without looking anything up")
    elif problem := agent.check():
        print(f"[--]   cannot call tools, so it answers without looking anything up: {problem}")
    else:
        print("[ok]   can call tools, so it can read skills before it asks")
    file = (
        Path(args.file)
        if args.file
        else files(__package__).joinpath("llm_check_hard.yaml" if args.hard else "llm_check.yaml")
    )
    source = file.read_text(encoding="utf-8")
    data = yaml.safe_load(source)
    good = total = 0
    for scenario in data["scenarios"]:
        scenario["skills"] = [{"owner": "", **s} for s in data["skills"]]
        for run in range(args.runs):
            print(f"\n{scenario['name']}, run {run + 1}")
            say = (lambda who, text: print(f"  {who}: {text}")) if args.show else (lambda *_: None)
            checks = [(f"uses the skill {n}", False) for n in scenario["expect"]["skills"]]
            try:
                shelf = Shelf(scenario["skills"])
                draft, n = interview(
                    scenario, args.turns, say, ask=lambda iv, shelf=shelf: interviewer.ask(iv, shelf)
                )
                checks = [("decided every open point", n["finished"]), *judge(draft, scenario["expect"])]
                print(
                    f"  {n['turns']} questions, {n['repairs']} answers had to be corrected, {n['looked']} things looked up, slowest {n['slowest']:.1f} s"
                )
                print(f"  {n['suggested']} of {n['asked']} questions came with a suggested answer")
                if args.show:
                    print(dump(draft))
            except (llm.ModelError, Invalid) as e:
                print(f"  stopped: {e}")
            for label, ok in checks:
                print(f"  [{'ok' if ok else 'FAIL'}] {label}")
            good, total = good + sum(ok for _, ok in checks), total + len(checks)
    print(
        f"\n{good} of {total} checks passed. {'Good enough.' if good >= args.need * total else 'Not good enough.'}"
    )
    return 0 if good >= args.need * total else 1


if __name__ == "__main__":
    sys.exit(main())
