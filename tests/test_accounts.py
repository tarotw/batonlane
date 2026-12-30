"""Signing in with a real LDAP server, and connecting an agent without ever showing it a password or a token."""

import re

import pytest
from batonlane_server import accounts, directory
from fastapi.testclient import TestClient

WEB = {"X-Batonlane-Platform": "dashboard"}


@pytest.fixture
def sign_in(api, company):
    def go(name, password=None, status=200):
        web = TestClient(api.app, headers=WEB)  # its own cookies; the app is already running
        r = web.post("/v1/auth/session", json={"username": name, "password": password or f"{name}-demo"})
        assert r.status_code == status, r.text
        web.said = r.json().get("detail")
        return web

    return go


def test_groups_decide_what_someone_may_do(sign_in):
    alice, bob = sign_in("alice"), sign_in(" Bob ", "bob-demo")
    assert alice.get("/v1/me").json() == {
        "name": "alice",
        "scopes": ["work"],
        "projects": ["*"],
        "human": True,
        "max_file": 25 * 1024 * 1024,
    }
    assert bob.get("/v1/me").json()["scopes"] == ["approve", "work"]
    assert "not in a group" in sign_in("carol", status=403).said


@pytest.mark.parametrize(
    ("name", "password"),
    [
        ("alice", "wrong"),
        ("nobody", "x"),
        ("*", "alice-demo"),
        ("alice)(uid=*", "alice-demo"),
        ("lookup", "lookup-demo"),
    ],
)
def test_wrong_names_and_passwords(sign_in, name, password):
    assert "is wrong" in sign_in(name, password, 403).said


def test_an_empty_password_never_reaches_the_directory(api, company):
    assert api.post("/v1/auth/session", json={"username": "alice", "password": ""}).status_code == 422
    assert directory.sign_in("alice", "") is None


def test_guessing_is_stopped_before_the_directory_locks_the_account(sign_in):
    for _ in range(accounts.TRIES):
        sign_in("alice", "guess", 403)
    assert "five minutes" in sign_in("alice", status=429).said
    sign_in("bob")


def test_encryption_and_certificates(company, ldap_server, monkeypatch):
    plain, secure, tls = ldap_server
    monkeypatch.setattr(company, "LDAP_CA_FILE", str(tls / "cert.pem"))
    monkeypatch.setattr(company, "LDAP_URL", secure)
    assert directory.sign_in("alice", "alice-demo").name == "Alice Chen"
    monkeypatch.setattr(company, "LDAP_URL", plain)
    monkeypatch.setattr(company, "LDAP_STARTTLS", True)
    assert directory.sign_in("alice", "alice-demo")
    monkeypatch.setattr(company, "LDAP_CA_FILE", "")  # a certificate nobody vouches for
    for url in (plain, secure):
        monkeypatch.setattr(company, "LDAP_URL", url)
        with pytest.raises(directory.Unavailable):
            directory.sign_in("alice", "alice-demo")


def test_a_directory_that_is_down_is_not_a_wrong_password(sign_in, company, monkeypatch):
    monkeypatch.setattr(company, "LDAP_URL", "ldap://127.0.0.1:1")
    assert "did not answer" in sign_in("alice", status=503).said
    monkeypatch.undo()


def test_groups_without_memberof(company, monkeypatch):
    monkeypatch.setattr(company, "LDAP_GROUP_BASE_DN", "ou=groups,dc=example,dc=com")
    found = directory._groups
    monkeypatch.setattr(
        directory,
        "_groups",
        lambda conn, e: found(conn, {**e, "attributes": {**e["attributes"], "memberOf": []}}),
    )
    assert "batonlane-leads" in directory.sign_in("bob", "bob-demo").groups


def test_signing_out_and_revoking(sign_in, admin):
    web = sign_in("alice")
    secret = web.cookies["batonlane_session"]
    web.delete("/v1/auth/session")
    web.cookies.set("batonlane_session", secret)
    assert web.get("/v1/me").status_code == 401  # the copy is worthless too
    web = sign_in("alice")
    admin("DELETE", "/tokens/alice")
    assert web.get("/v1/me").status_code == 401


def test_another_website_cannot_use_the_cookie(sign_in):
    web = sign_in("bob")
    del web.headers["X-Batonlane-Platform"]
    assert web.post("/v1/designs", json={}).status_code == 403
    r = web.post("/v1/auth/session", json={"username": "bob", "password": "bob-demo"})
    cookie = r.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=strict" in cookie


def test_connecting_an_agent(api, sign_in):
    ask = api.post("/v1/device", json={"label": "codex on laptop"}).json()
    assert re.fullmatch(r"[B-Z]{4}-[B-Z]{4}", ask["user_code"]) and ask["url"].endswith(
        "#/connect/" + ask["user_code"]
    )
    device = {"device_code": ask["device_code"]}
    assert api.post("/v1/device/token", json=device).status_code == 202
    bob = sign_in("bob")
    assert bob.get(f"/v1/device/{ask['user_code']}").json()["label"] == "codex on laptop"
    assert bob.post(f"/v1/device/{ask['user_code']}/confirm").status_code == 200
    token = api.post("/v1/device/token", json=device).json()["token"]
    assert api.post("/v1/device/token", json=device).status_code == 404  # only once
    agent = {"Authorization": f"Bearer {token}"}
    me = api.get("/v1/me", headers=agent).json()
    assert (
        me["name"] == "bob" and me["scopes"] == ["work"] and not me["human"]
    )  # Bob may approve, his agent may not

    other = api.post("/v1/device", json={}).json()["user_code"]
    assert (
        api.post(f"/v1/device/{other}/confirm", headers=agent).status_code == 403
    )  # an agent connects no agents
    mine = bob.get("/v1/agents").json()
    assert [a["label"] for a in mine] == ["codex on laptop"]
    assert sign_in("alice").delete(f"/v1/agents/{mine[0]['id']}").status_code == 404
    assert bob.delete(f"/v1/agents/{mine[0]['id']}").status_code == 200
    assert api.get("/v1/me", headers=agent).status_code == 401


def test_finding_colleagues(sign_in):
    alice = sign_in("alice")
    assert alice.get("/v1/people?q=lin").json() == [{"username": "bob", "name": "Bob Lin"}]
    assert alice.get("/v1/people?q=*)").json() == []


def test_without_a_directory(api):
    assert api.get("/v1/auth").json() == {"directory": False}
    assert api.post("/v1/auth/session", json={"username": "a", "password": "b"}).status_code == 404
    assert api.post("/v1/device", json={}).status_code == 404
