"""What a person fills in or uploads: when a workflow starts, or at one of its steps.

In a workflow file a plain name is a line of text, as it always was. Everything else says what it is:

    inputs:
      - build
      - {name: spec, label: 規格書, type: file, accept: [.pdf, .docx]}

`check` decides whether a value fits, for the page, the command line and schedules alike.
"""

import math
import re
from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_serializer, model_validator

from .errors import Invalid

NAME = re.compile(r"[^\W\d]\w*")  # in any language
LINK = re.compile(r"[a-zA-Z][a-zA-Z0-9+.-]+://\S+|\\\\\S.*")  # an address, or a Windows share
MAX_FILES = 20  # in one field

Kind = Literal["text", "lines", "number", "date", "choice", "file"]


class Ask(BaseModel):
    """One thing to fill in."""

    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=100)  # for {{name}} and for commands
    label: str = Field(default="", max_length=200)  # what people read. Empty: the name
    type: Kind = "text"  # lines: a longer text. file: an upload, or a link to where the file is
    required: bool = True
    many: bool = False  # several files, or several of the options
    options: list[str] = Field(default=[], max_length=50)  # of a choice
    accept: list[str] = Field(default=[], max_length=20)  # endings of files, such as .pdf. Empty: any
    help: str = Field(default="", max_length=500)

    @model_validator(mode="before")
    @classmethod
    def _short(cls, data):
        if isinstance(data, str):
            return {"name": data}
        if isinstance(data, dict) and "type" not in data:  # what it lists says what it is
            kind = "choice" if data.get("options") else "file" if data.get("accept") else None
            return {**data, "type": kind} if kind else data
        return data

    @model_validator(mode="after")
    def _fits(self):
        said = set(self.model_fields_set)
        self._tidy()
        # What was not said stays unsaid, see grill._same.
        self.__pydantic_fields_set__.intersection_update(said)
        return self

    def _tidy(self) -> None:
        self.name, self.label = self.name.strip(), self.label.strip()
        self.options = list(dict.fromkeys(o.strip() for o in self.options if o.strip()))
        self.accept = list(
            dict.fromkeys("." + a.strip().lower().lstrip("*").lstrip(".") for a in self.accept if a.strip())
        )
        if odd := [a for a in self.accept if not re.fullmatch(r"\.[a-z0-9][a-z0-9.+_-]*", a)]:
            raise ValueError(f"'{self.name}': accept lists endings of files, such as .pdf, not {odd[0]}")
        if self.type == "choice" and len(self.options) < 2:
            raise ValueError(f"'{self.name}' is a choice, so it needs at least two options")
        # Left over from another type, for example after a change on the page.
        if self.type != "choice":
            self.options = []
        if self.type != "file":
            self.accept = []
        if self.type not in ("choice", "file"):
            self.many = False

    @model_serializer(mode="wrap")
    def _brief(self, handler):
        """A line of text stays the plain name that it was before there was anything else."""
        return self.name if self == Ask(name=self.name) else handler(self)

    @property
    def called(self) -> str:
        return self.label or self.name.replace("_", " ")


def check_names(asks: list[Ask]) -> None:
    """ValueError if they cannot be told apart or cannot be written as {{name}}."""
    names = [a.name for a in asks]
    if bad := [n for n in names if not NAME.fullmatch(n)]:
        raise ValueError(f"input names use letters, digits and _ only: {', '.join(bad)}")
    if len(set(names)) != len(names):
        twice = next(n for n in names if names.count(n) > 1)
        raise ValueError(f"there are two inputs called '{twice}'")


def blank(value) -> bool:
    return value is None or value == [] or isinstance(value, str) and not value.strip()


def check(ask: Ask, value):
    """The value as it is kept: a text, or for files the list of uploads and links. Invalid says what is wrong."""
    if ask.type == "file":
        found = [str(v).strip() for v in (value if isinstance(value, list) else [value])]
        found = list(dict.fromkeys(v for v in found if v))
        if len(found) > (MAX_FILES if ask.many else 1):
            raise Invalid(f"'{ask.name}' takes {f'at most {MAX_FILES} files' if ask.many else 'one file'}")
        for v in found:
            if not re.fullmatch(r"[UA]-\d+", v) and not (LINK.fullmatch(v) and len(v) <= 2000):
                raise Invalid(
                    f"'{ask.name}' is a file: upload it, or give a link to it, not the text '{v[:80]}'"
                )
        return found
    if ask.type == "choice":
        given = value if isinstance(value, list) else [str(value).strip()]
        if ask.many and not isinstance(value, list) and given[0] not in ask.options:
            given = [x.strip() for x in re.split(r"[,，、\n]", given[0]) if x.strip()]
        if len(given) > 1 and not ask.many or [g for g in given if g not in ask.options]:
            raise Invalid(
                f"'{ask.name}' has to be {'some' if ask.many else 'one'} of: {' | '.join(ask.options)}"
            )
        return ", ".join(o for o in ask.options if o in given)
    if isinstance(value, list):
        raise Invalid(f"'{ask.name}' takes one value")
    if ask.type == "number":
        try:
            if isinstance(value, bool) or not math.isfinite(float(value)):
                raise ValueError
        except (ValueError, OverflowError):
            raise Invalid(f"'{ask.name}' has to be a number, not '{str(value)[:80]}'") from None
        return value.strip() if isinstance(value, str) else value
    if ask.type == "date":
        try:
            return date.fromisoformat(str(value).strip()).isoformat()
        except ValueError:
            raise Invalid(f"'{ask.name}' has to be a date such as 2026-12-30") from None
    return value


def check_all(asks: list[Ask], given: dict, had: dict | None = None, *, old_way: bool = False) -> dict:
    """Every value that was given, checked. Invalid if a required one is neither here nor in `had`.

    `old_way`: a line of text may be sent empty, because schedules from before did that.
    """
    known, had = {a.name: a for a in asks}, had or {}
    values = {}
    for name, value in given.items():
        a = known.get(name)
        if a and blank(value) and not (old_way and a.type == "text" and value is not None):
            continue
        kept = check(a, value) if a else value
        if a and a.type in ("choice", "file") and blank(kept):  # only separators, or an empty link
            continue
        values[name] = kept
    if missing := [a.name for a in asks if a.required and a.name not in values and blank(had.get(a.name))]:
        raise Invalid(f"missing workflow input(s): {', '.join(missing)}")
    return values
