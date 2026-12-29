"""The company directory (LDAP or Active Directory). Nothing else in Batonlane speaks LDAP.

Signing in is search then bind: a service account finds the person, and then their own password is
tried on the entry that was found. Batonlane never stores the password.
"""

import logging
from dataclasses import dataclass, field

import ldap3
from ldap3.core.exceptions import LDAPException
from ldap3.utils.conv import escape_filter_chars

from . import config
from .errors import Unavailable

log = logging.getLogger("batonlane")


@dataclass
class Person:
    username: str
    name: str
    groups: set[str] = field(default_factory=set)  # lower case, each as its full DN and as its short name


def enabled() -> bool:
    return bool(config.LDAP_URL)


def _connect(user: str, password: str) -> ldap3.Connection:
    tls = ldap3.Tls(validate=2, ca_certs_file=config.LDAP_CA_FILE or None)  # 2 is ssl.CERT_REQUIRED
    server = ldap3.Server(config.LDAP_URL, tls=tls, connect_timeout=5, get_info=ldap3.NONE)
    conn = ldap3.Connection(
        server, user or None, password or None, receive_timeout=10, auto_referrals=False, check_names=False
    )
    conn.open()
    if config.LDAP_STARTTLS and not conn.start_tls():
        raise LDAPException("the directory refused STARTTLS")
    return conn


def _service() -> ldap3.Connection:
    conn = _connect(config.LDAP_BIND_DN, config.LDAP_BIND_PASSWORD)
    if not conn.bind():
        raise LDAPException(f"the lookup account cannot sign in: {conn.result['description']}")
    return conn


def _find(conn, condition: str, limit: int) -> list[dict]:
    attributes = [config.LDAP_USER_ATTR, config.LDAP_NAME_ATTR, "memberOf"]
    text = f"(&{config.LDAP_USER_FILTER}{condition})"
    conn.search(config.LDAP_BASE_DN, text, attributes=attributes, size_limit=limit)
    if conn.result["result"] not in (0, 4, 32):  # fine, more than the limit, base not there
        raise LDAPException(f"search failed: {conn.result['description']}")
    return [e for e in conn.response or [] if e["type"] == "searchResEntry"]


def _one(entry: dict, attribute: str) -> str:
    value = next((v for k, v in entry["attributes"].items() if k.lower() == attribute.lower()), "")
    value = value[0] if isinstance(value, list) and value else value
    return str(value or "")


def _nested(entry: dict) -> set[str]:
    """Groups inside groups, which only Active Directory can look up by itself. Slow in a very large one."""
    if all(r["group"] == "*" for r in config.LDAP_ROLES):
        return set()  # nobody asks
    domain = ",".join(p for p in config.LDAP_BASE_DN.split(",") if p.strip().lower().startswith("dc="))
    dn = escape_filter_chars(entry["dn"])
    try:
        conn = _service()
        try:
            conn.search(
                domain, f"(&(objectClass=group)(member:1.2.840.113556.1.4.1941:={dn}))", attributes=["cn"]
            )
            if conn.result["result"]:
                raise LDAPException(conn.result["description"])
            return {e["dn"] for e in conn.response or [] if e["type"] == "searchResEntry"}
        finally:
            conn.unbind()
    except (LDAPException, OSError) as e:
        log.warning("looking up nested groups failed, so only direct groups count: %s", e)
        return set()


def _groups(conn, entry: dict) -> set[str]:
    found = {str(g) for k, v in entry["attributes"].items() if k.lower() == "memberof" for g in v}
    if config.LDAP_AD:
        found |= _nested(entry)
    if config.LDAP_GROUP_BASE_DN:
        dn = escape_filter_chars(entry["dn"])
        uid = escape_filter_chars(_one(entry, config.LDAP_USER_ATTR))
        conn.search(
            config.LDAP_GROUP_BASE_DN,
            f"(|(member={dn})(uniqueMember={dn})(memberUid={uid}))",
            attributes=["cn"],
        )
        found |= {e["dn"] for e in conn.response or [] if e["type"] == "searchResEntry"}
    names = set()
    for dn in found:
        names |= {dn.lower(), dn.split(",")[0].partition("=")[2].lower()}
    return names


def _guard(work):
    try:
        return work()
    except (LDAPException, OSError) as e:
        log.error("directory problem: %s", e)
        raise Unavailable(
            "The company directory did not answer. Try again, or tell your administrator."
        ) from None


def account(typed: str) -> str:
    """What people type, as an account name. In Active Directory, CORP\\alice and alice@corp.example.com are alice."""
    name = typed.strip().lower()
    return name.rpartition("\\")[2].partition("@")[0] if config.LDAP_AD else name


def sign_in(username: str, password: str) -> Person | None:
    """The person, or None when the name or the password is wrong."""
    if not username or not password:  # an empty password would be an anonymous bind, which succeeds
        return None

    def work():
        conn = _service()
        try:
            found = _find(conn, f"({config.LDAP_USER_ATTR}={escape_filter_chars(username)})", 2)
            if len(found) != 1:
                return None
            own = _connect(found[0]["dn"], password)
            try:
                if not own.bind():
                    return None
            finally:
                own.unbind()
            return Person(
                username=_one(found[0], config.LDAP_USER_ATTR).lower(),
                name=_one(found[0], config.LDAP_NAME_ATTR),
                groups=_groups(conn, found[0]),
            )
        finally:
            conn.unbind()

    return _guard(work)


def person(username: str) -> Person | None:
    """Someone who signed in before, as the directory knows them now. None once the account is gone or disabled."""

    def work():
        conn = _service()
        try:
            found = _find(conn, f"({config.LDAP_USER_ATTR}={escape_filter_chars(username)})", 2)
            if len(found) != 1:
                return None
            groups = _groups(conn, found[0])
            return Person(username, _one(found[0], config.LDAP_NAME_ATTR), groups)
        finally:
            conn.unbind()

    return _guard(work)


def search(text: str) -> list[dict]:
    """Colleagues whose account or name contains `text`, for picking who gets a step."""

    def work():
        conn = _service()
        try:
            x = escape_filter_chars(text)
            found = _find(conn, f"(|({config.LDAP_USER_ATTR}=*{x}*)({config.LDAP_NAME_ATTR}=*{x}*))", 8)
        finally:
            conn.unbind()
        return [
            {"username": _one(e, config.LDAP_USER_ATTR).lower(), "name": _one(e, config.LDAP_NAME_ATTR)}
            for e in found
        ]

    return _guard(work)
