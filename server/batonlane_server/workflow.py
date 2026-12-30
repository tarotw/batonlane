"""Workflow files: YAML steps with dependencies, turned into tickets."""

import hashlib
import re
from graphlib import CycleError, TopologicalSorter
from typing import Annotated, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from .asks import Ask, check_names
from .errors import Invalid

SLUG = r"^[a-z0-9][a-z0-9._-]{0,63}$"
STARTER, ANYONE = "@starter", "@anyone"  # assignees that are worked out when a case is created
OTHER = "@other"  # a reviewer: anyone but the person who did the step
VAR = re.compile(r"\{\{\s*([^\W\d]\w*)\s*\}\}")  # in any language


Judge = Annotated[str, Field(min_length=1, max_length=200)]


class Gate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    before: bool = False
    after: bool = False


class Route(BaseModel):
    """A way back: when this turns out, the work goes on again from an earlier step."""

    model_config = ConfigDict(extra="forbid")
    to: str = Field(pattern=SLUG)
    when: str = Field(min_length=1, max_length=500)


class OnlyIf(BaseModel):
    """Do this step only when an earlier one ended with one of these results. Otherwise it is left out."""

    model_config = ConfigDict(extra="forbid")
    step: str = Field(pattern=SLUG)
    results: list[Annotated[str, Field(min_length=1, max_length=100)]] = Field(min_length=1, max_length=10)


def accounts(who: str | None) -> list[str]:
    """The people named in one place: `bob`, or `bob, eva` for whoever of them is free."""
    return [x.strip().lower() for x in (who or "").split(",") if x.strip() and x.strip()[0] != "@"]


def tidy_who(who: str) -> str:
    """One way to write `bob, eva`, so that the same people are the same lane."""
    return ", ".join(dict.fromkeys(x.strip().lower() for x in who.split(",") if x.strip()))


class Step(BaseModel):
    model_config = ConfigDict(extra="forbid")
    key: str = Field(pattern=SLUG)
    title: str = Field(min_length=1, max_length=200)
    instructions: str = Field(default="", max_length=20_000)
    needs: list[str] = []
    requires: list[str] = []
    resources: list[str] = []
    priority: int = Field(default=2, ge=0, le=4)
    gate: Gate = Gate()
    assignee: str | None = None
    skill: str | None = Field(default=None, max_length=100)
    by: Literal["agent", "person"] | None = None  # person: done by hand, so an unattended worker skips it
    gap: str = Field(default="", max_length=1000)  # the skill that is missing, for whoever could write it
    deliver: str = Field(default="", max_length=2000)  # what the next step must find when it starts
    outputs: list[Annotated[str, Field(min_length=1, max_length=200)]] = Field(default=[], max_length=20)
    asks: list[Ask] = Field(default=[], max_length=30)  # what whoever does it fills in or uploads
    # Who decides, one after the other: accounts, `a, b` for either of two, or @other. Empty: anyone who may approve.
    approvers: list[Judge] = Field(default=[], max_length=5)  # before it starts
    reviewers: list[Judge] = Field(default=[], max_length=5)  # of the result
    results: list[Annotated[str, Field(min_length=1, max_length=100)]] = Field(default=[], max_length=10)
    only_if: OnlyIf | None = None
    rework: list[Route] = Field(default=[], max_length=10)
    max_attempts: int = Field(default=3, ge=1, le=20)

    @model_validator(mode="before")
    @classmethod
    def _one_reviewer(cls, data):
        """`reviewer`, a single name for every gate of the step, is a short way to write the two lists."""
        if isinstance(data, dict) and "reviewer" in data:
            data = dict(data)
            who = data.pop("reviewer")
            gate = data.get("gate") or {}
            gate = gate.model_dump() if isinstance(gate, Gate) else gate
            if who and isinstance(gate, dict):
                if gate.get("before"):
                    data.setdefault("approvers", [who])
                if gate.get("after") or not gate.get("before"):
                    data.setdefault("reviewers", [who])
        return data

    @model_validator(mode="after")
    def _review(self):
        """Naming who decides asks for the decision, so it cannot be written down and then never happen."""
        if (self.approvers and not self.gate.before) or (self.reviewers and not self.gate.after):
            self.gate = Gate(
                before=self.gate.before or bool(self.approvers), after=self.gate.after or bool(self.reviewers)
            )
        if len(set(self.results)) != len(self.results):
            raise ValueError("the results of a step must be different from each other")
        try:
            check_names(self.asks)
        except ValueError as e:
            raise ValueError(f"step '{self.key}': {e}") from None
        if len(self.results) == 1:
            raise ValueError("a step with results needs at least two, or there is nothing to tell apart")
        return self


class Steps(BaseModel):
    """Steps that name each other only, with no cycle. Sorted so that needs come first."""

    model_config = ConfigDict(extra="forbid")
    steps: list[Step] = Field(min_length=1, max_length=200)

    @model_validator(mode="after")
    def _graph(self):
        by_key = {s.key: s for s in self.steps}
        if len(by_key) != len(self.steps):
            raise ValueError("step keys must be unique")
        for s in self.steps:
            if missing := set(s.needs) - by_key.keys():
                raise ValueError(f"step '{s.key}' needs unknown step(s): {', '.join(sorted(missing))}")
        try:
            order = TopologicalSorter({s.key: s.needs for s in self.steps}).static_order()
            self.steps = [by_key[k] for k in order]
        except CycleError as e:
            raise ValueError(f"steps form a cycle: {' -> '.join(e.args[1])}") from None
        earlier: dict[str, set[str]] = {}
        for s in self.steps:
            earlier[s.key] = set(s.needs).union(*(earlier[n] for n in s.needs))
            for r in s.rework:
                if r.to not in earlier[s.key]:
                    raise ValueError(
                        f"step '{s.key}' cannot go back to '{r.to}', which does not come before it"
                    )
            if s.only_if:
                asked = by_key.get(s.only_if.step)
                if s.only_if.step not in s.needs:
                    raise ValueError(
                        f"step '{s.key}' depends on the result of '{s.only_if.step}', so it must need it"
                    )
                if odd := [x for x in s.only_if.results if x not in asked.results]:
                    raise ValueError(f"step '{s.only_if.step}' has no result called: {', '.join(odd)}")
        return self


def short_name(title: str) -> str:
    """A name for addresses and commands. A title in Chinese gives one that says nothing, but always the same."""
    if title.isascii() and (plain := re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:40].strip("-")):
        return plain
    return "wf-" + hashlib.sha256(title.encode()).hexdigest()[:6]


def _apart(inputs: list[Ask], steps: list[Step]) -> None:
    """{{name}} has to mean one thing."""
    names = {i.name for i in inputs}
    if both := next((a.name for s in steps for a in s.asks if a.name in names), None):
        raise ValueError(
            f"'{both}' is asked for at the start and again at a step. Give one of them another name"
        )


class Workflow(Steps):
    name: str = Field(pattern=SLUG)
    title: str = Field(default="", max_length=100)  # what people call it, in their language
    description: str = ""
    inputs: list[Ask] = []

    @model_validator(mode="after")
    def _names(self):
        _apart(self.inputs, self.steps)
        return self


class Draft(Steps):
    """A workflow that is not finished: it may have no name and no steps yet."""

    name: str = Field(default="", pattern=SLUG + "|^$")
    title: str = Field(default="", max_length=100)
    description: str = Field(default="", max_length=2000)
    inputs: list[Ask] = Field(default=[], max_length=50)
    steps: list[Step] = Field(default=[], max_length=200)

    @model_validator(mode="after")
    def _inputs(self):
        """Everything written as {{name}} is an input, whether or not someone listed it."""
        used = [
            v
            for s in self.steps
            for v in VAR.findall(" ".join([s.title, s.instructions, s.deliver, *s.outputs]))
        ]
        have = {i.name for i in self.inputs} | {a.name for s in self.steps for a in s.asks}
        self.inputs = [*self.inputs, *(Ask(name=v) for v in dict.fromkeys(used) if v not in have)]
        if self.title.strip() and not self.name:
            self.name = short_name(self.title.strip())
        check_names(self.inputs)
        _apart(self.inputs, self.steps)
        return self


def dump(draft: Draft) -> str:
    """The YAML file for a draft, without everything that has its default value."""
    data = draft.model_dump(exclude_defaults=True)
    order = {k: data[k] for k in ("name", "title", "description", "inputs", "steps") if k in data}
    return yaml.safe_dump(order, allow_unicode=True, sort_keys=False, width=100)


def problems(e: ValidationError) -> str:
    return "; ".join(f"{'.'.join(map(str, x['loc']))}: {x['msg']}".lstrip(": ") for x in e.errors())


def parse(source: str) -> Workflow:
    try:
        return Workflow.model_validate(yaml.safe_load(source))
    except yaml.YAMLError as e:
        raise Invalid(f"workflow is not valid YAML: {e}") from None
    except ValidationError as e:
        raise Invalid(problems(e)) from None
    except (ValueError, RecursionError) as e:  # a date that does not exist, or lists in lists in lists
        raise Invalid(f"workflow cannot be read: {e}") from None


def fill(text: str, inputs: dict) -> str:
    def sub(m: re.Match) -> str:
        if m[1] not in inputs:
            raise Invalid(f"missing workflow input '{m[1]}'")
        return str(inputs[m[1]])

    return VAR.sub(sub, text)


def render(wf: Workflow, inputs: dict) -> list[Step]:
    """The steps with the values in place. `inputs`: name and text of what was filled in at the start."""
    if missing := [i.name for i in wf.inputs if i.required and i.name not in inputs]:
        raise Invalid(f"missing workflow input(s): {', '.join(missing)}")
    values = {i.name: "-" for i in wf.inputs} | inputs  # what is optional and was left out
    # Nobody knows yet what will be filled in at a later step, so its text says where to look.
    values |= {a.name: f"({a.called}: {s.title})" for s in wf.steps for a in s.asks}
    return [
        s.model_copy(
            update={
                "title": " ".join(fill(s.title, values).split())[:200],
                "instructions": fill(s.instructions, values),
                "deliver": fill(s.deliver, values),
                "outputs": [fill(o, values)[:200] for o in s.outputs],
            }
        )
        for s in wf.steps
    ]
