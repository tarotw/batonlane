"""The systems that a step on the web page may use. Each is an MCP server that an administrator wrote into one file.

A skill only names what it needs. The address, the rights and what has to be confirmed come from the administrator's
file, because anyone can publish a skill, and must not be able to send someone's identity to a place of their choice.
"""

import hashlib
import logging
import os
import re
import ssl
import time
from pathlib import Path
from typing import Literal

import httpx2
import jwt
import yaml
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator
from pydantic_ai.mcp import MCPToolset

from . import config
from .errors import Invalid

log = logging.getLogger("batonlane")
TOKEN_SECONDS = 300


class LongJob(BaseModel):
    """How to find out whether the work that a tool started is over."""

    model_config = ConfigDict(extra="forbid")

    status: str  # the tool that tells how it goes. It is asked by the server, so it may only read
    id: str = "id"  # the field with the id, in the answer of the tool that starts the work
    argument: str = ""  # what `status` calls that id. Empty: the same name
    field: str = "state"  # the field in the answer of `status` ...
    done: list[str] = Field(min_length=1)  # ... and its values when the work is over, well or badly
    every: int = Field(default=60, ge=1, le=1800)  # seconds between two questions
    hours: float = Field(default=48, gt=0, le=24 * 30)  # after that nobody waits any more


class Connection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(pattern=r"^[a-z][a-z0-9-]{0,30}$")
    title: str = ""  # what people call this system
    description: str = ""
    url: str = Field(pattern=r"^https?://")
    # signed: the person who works on the step, in a token that Batonlane signs. service: one account for everybody.
    identity: Literal["signed", "service"]
    audience: str = ""  # whom a signed token is for. Empty: the url
    token_env: str = ""  # service: the environment variable of the server that has the token
    projects: list[str] = ["*"]
    limit: int = Field(default=4, ge=1)  # calls at the same time, for all people together
    tools: dict[str, Literal["read", "confirm"]]  # a tool that is not here does not exist for the agent
    labels: dict[str, str] = {}  # what a tool does, in the words of the people who confirm it
    jobs: dict[str, LongJob] = {}  # by the tool that starts it

    @model_validator(mode="after")
    def _fits(self):
        if self.identity == "service" and self.token_env and not os.environ.get(self.token_env):
            raise ValueError(f"the environment variable {self.token_env} is not set")
        if unknown := self.labels.keys() - self.tools.keys():
            raise ValueError(f"labels: {', '.join(sorted(unknown))} is not one of the tools")
        for tool, job in self.jobs.items():
            if tool not in self.tools:
                raise ValueError(f"jobs: {tool} is not one of the tools")
            if self.tools.get(job.status) != "read":
                raise ValueError(
                    f"jobs: {job.status}, the status of {tool}, has to be a tool of the kind 'read'"
                )
        if self.identity == "signed" and not config.SIGNING_KEY_FILE:
            raise ValueError("identity 'signed' needs BATONLANE_SIGNING_KEY_FILE")
        return self


_read: tuple[tuple, dict[str, Connection]] | None = None


def all_() -> dict[str, Connection]:
    """What the file says now. It is read again when it changes."""
    global _read
    if not config.CONNECTIONS_FILE:
        return {}
    path = Path(config.CONNECTIONS_FILE)
    try:
        stamp = (str(path), path.stat().st_mtime_ns, config.SIGNING_KEY_FILE)
        if _read and _read[0] == stamp:
            return _read[1]
        found = [Connection.model_validate(x) for x in yaml.safe_load(path.read_text(encoding="utf-8")) or []]
    except ValidationError as e:
        first = e.errors()[0]
        where = ".".join(map(str, first["loc"]))
        raise Invalid(f"{path.name}: {where}: {first['msg']}") from None
    except (OSError, yaml.YAMLError, TypeError) as e:
        raise Invalid(f"{path.name} cannot be read: {e}") from None
    names = [x.name for x in found]
    if len(names) != len(set(names)):
        raise Invalid(f"{path.name} has two connections with the same name")
    _read = stamp, {x.name: x for x in found}
    return _read[1]


def lacking(names: list[str], project: str) -> str:
    """Why a step in this project cannot use these connections. Empty if it can."""
    try:
        have = all_()
    except Invalid as e:
        return f"The administrator's list of connections has a mistake. {e}"
    for n in names:
        if n not in have:
            return f"The skill needs the connection '{n}', which is not set up on this server."
        if not {"*", project} & set(have[n].projects):
            return f"The connection '{n}' may not be used in the project '{project}'."
    return ""


def shared() -> set[str]:
    """Those where the other side sees one account for everybody, not the person."""
    try:
        return {n for n, x in all_().items() if x.identity == "service"}
    except Invalid:
        return set()


def words(name: str | None, tool: str) -> dict:
    """What to call a system and what it does, for a person who does not know its tools."""
    try:
        x = all_().get(name or "")
    except Invalid:
        x = None
    return {"system": (x and x.title) or name, "label": (x and x.labels.get(tool)) or tool.replace("_", " ")}


# --- who is calling ---


def _key():
    try:
        key = serialization.load_pem_private_key(Path(config.SIGNING_KEY_FILE).read_bytes(), None)
    except (OSError, ValueError, TypeError) as e:
        raise Invalid(f"BATONLANE_SIGNING_KEY_FILE cannot be read: {e}") from None
    if isinstance(key, rsa.RSAPrivateKey) and key.key_size >= 2048:
        return key, "RS256"
    if isinstance(key, ec.EllipticCurvePrivateKey) and key.curve.name == "secp256r1":
        return key, "ES256"
    raise Invalid("BATONLANE_SIGNING_KEY_FILE needs an RSA key of at least 2048 bits, or a P-256 key")


def _id(key) -> str:
    der = key.public_key().public_bytes(
        serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    return hashlib.sha256(der).hexdigest()[:16]


def issuer() -> str:
    return config.PUBLIC_URL or "batonlane"


def public_keys() -> dict:
    """What the other side checks a signed token with. Served at /.well-known/jwks.json."""
    if not config.SIGNING_KEY_FILE:
        return {"keys": []}
    key, algorithm = _key()
    kind = jwt.algorithms.RSAAlgorithm if algorithm == "RS256" else jwt.algorithms.ECAlgorithm
    return {
        "keys": [
            {
                **kind.to_jwk(key.public_key(), as_dict=True),
                "alg": algorithm,
                "use": "sig",
                "kid": _id(key),
            }
        ]
    }


def _bearer(x: Connection, person: str, ticket: str) -> str:
    if x.identity == "service":
        return os.environ.get(x.token_env, "") if x.token_env else ""
    key, algorithm = _key()
    now = int(time.time())
    claims = {
        "iss": issuer(),
        "sub": person,
        "aud": x.audience or x.url,
        "iat": now,
        "exp": now + TOKEN_SECONDS,
        "ticket": ticket,
    }
    return jwt.encode(claims, key, algorithm, {"kid": _id(key)})


def toolset(x: Connection, person: str, ticket: str) -> MCPToolset:
    """The connection for one person and one run. Every request carries a fresh token."""

    async def sign(request) -> None:
        if token := _bearer(x, person, ticket):
            request.headers["Authorization"] = f"Bearer {token}"

    # `runs` ends a call that takes too long. This is only longer, or the whole connection would end with the call.
    patience = config.CALL_SECONDS + 30
    http = httpx2.AsyncClient(
        verify=ssl.create_default_context(),
        follow_redirects=False,  # it would carry the person's identity to another place
        timeout=httpx2.Timeout(patience, connect=10),
        event_hooks={"request": [sign]},
    )
    # 'error': the caller has to tell a refusal, which is an answer, from a call whose outcome nobody knows.
    return MCPToolset(x.url, id=x.name, http_client=http, tool_error_behavior="error", read_timeout=patience)


TOOL_NAME = re.compile(r"[A-Za-z0-9_-]{1,64}")


def named(x: Connection, tool: str) -> str | None:
    """The name of a tool for the model, which tells two systems apart."""
    name = f"{x.name}_{tool}"
    return name if TOOL_NAME.fullmatch(name) else None
