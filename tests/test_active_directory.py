"""Signing in with a real Active Directory domain, served by Samba.

Skipped unless this is root on a machine with Samba (Debian and Ubuntu: apt install samba samba-ad-dc) where
nothing uses the LDAP ports. BATONWORKS_TEST_SAMBA_TOOL can hold another command for samba-tool.
"""

import os
import re
import shlex
import shutil
import socket
import subprocess
import time

import pytest
from batonworks_server import accounts, directory

TOOL = shlex.split(os.environ.get("BATONWORKS_TEST_SAMBA_TOOL", "samba-tool"))


@pytest.fixture(scope="module")
def domain(tmp_path_factory):
    if os.geteuid() or not shutil.which(TOOL[0]) or not shutil.which("samba"):
        pytest.skip("needs root and Samba")
    with socket.socket() as s:
        if not s.connect_ex(("127.0.0.1", 636)):
            pytest.skip("something already uses port 636")
    root = tmp_path_factory.mktemp("ad")
    conf, cert, key = root / "dc/etc/smb.conf", root / "cert.pem", root / "key.pem"

    def tool(*args):
        subprocess.run([*TOOL, *args], check=True, capture_output=True)

    tool("domain", "provision", "--realm=CORP.EXAMPLE.COM", "--domain=CORP", "--dns-backend=NONE", "--host-name=dc1",
         "--host-ip=127.0.0.1", "--adminpass=Admin-pass-1!", f"--targetdir={root}/dc")  # fmt: skip
    subprocess.run(
        ["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "2", "-subj", "/CN=localhost",
         "-addext", "subjectAltName=DNS:localhost", "-keyout", key, "-out", cert],
        check=True, capture_output=True,
    )  # fmt: skip
    key.chmod(0o600)
    ours = f"server services = ldap\n\ttls certfile = {cert}\n\ttls keyfile = {key}\n\ttls cafile = {cert}\n"
    ours += "\tinterfaces = lo\n\tbind interfaces only = yes\n"
    conf.write_text(re.sub(r"server services = .*\n", ours, conf.read_text()))
    here = ("-s", str(conf))
    tool("ou", "create", "OU=Staff", *here)
    tool("user", "create", "svc-batonworks", "Lookup-pass-1!", *here)
    for name, first, last in (("alice", "小華", "陳"), ("bob", "Bob", "Lin"), ("gone", "No", "Longer")):
        names = (f"--given-name={first}", f"--surname={last}")
        tool("user", "create", name, f"{name.title()}-pass-1!", "--userou=OU=Staff", *names, *here)
    tool("user", "disable", "gone", *here)
    # Bob is not in batonworks-leads himself. He is in lab-managers, and that group is.
    for group, members in (
        ("lab-managers", "bob"),
        ("batonworks-leads", "lab-managers"),
        ("batonworks-users", "alice,gone"),
    ):
        tool("group", "add", group, *here)
        tool("group", "addmembers", group, members, *here)
    with open(root / "log", "w") as log:
        p = subprocess.Popen(["samba", "-i", *here], stdout=log, stderr=log)
    for _ in range(150):
        with socket.socket() as s:
            if not s.connect_ex(("127.0.0.1", 636)):
                break
        assert p.poll() is None, (root / "log").read_text()
        time.sleep(0.2)
    yield cert
    p.terminate()
    p.wait(20)


@pytest.fixture
def corp(api, domain, monkeypatch):
    from batonworks_server import config, db

    for name, value in {
        "LDAP_AD": True,
        "LDAP_URL": "ldaps://localhost",
        "LDAP_CA_FILE": str(domain),
        "LDAP_BIND_DN": "svc-batonworks@corp.example.com",
        "LDAP_BIND_PASSWORD": "Lookup-pass-1!",
        "LDAP_BASE_DN": "OU=Staff,DC=corp,DC=example,DC=com",
        "LDAP_USER_ATTR": "sAMAccountName",
        "LDAP_NAME_ATTR": "displayName",
        "LDAP_USER_FILTER": config.AD_USERS,
        "LDAP_ROLES": [
            {"group": "batonworks-users", "scopes": ["work"]},
            {"group": "Batonworks-Leads", "scopes": ["approve"]},
        ],
    }.items():
        monkeypatch.setattr(config, name, value)
    with db.tx() as c:
        c.execute("DELETE FROM login_failures")
    return config


def test_people_and_groups(corp):
    alice = directory.sign_in("alice", "Alice-pass-1!")
    assert (alice.username, alice.name) == ("alice", "小華 陳") and "batonworks-leads" not in alice.groups
    assert accounts.role(directory.sign_in("bob", "Bob-pass-1!").groups)[0] == [
        "approve"
    ]  # a group in a group
    assert directory.sign_in("alice", "wrong") is None
    assert directory.sign_in("gone", "Gone-pass-1!") is None  # disabled
    assert (
        directory.search("陳") == [{"username": "alice", "name": "小華 陳"}]
        and directory.search("gone") == []
    )


def test_every_way_to_type_an_account_is_one_account(corp, api):
    for typed in ("Alice", "CORP\\alice", "alice@corp.example.com"):
        r = api.post("/v1/auth/session", json={"username": typed, "password": "Alice-pass-1!"})
        assert r.status_code == 200, r.text
    api.cookies.clear()
    for i in range(accounts.TRIES):  # otherwise each spelling would get its own five tries
        api.post("/v1/auth/session", json={"username": f"d{i}\\alice", "password": "wrong"})
    r = api.post("/v1/auth/session", json={"username": "alice", "password": "Alice-pass-1!"})
    assert r.status_code == 429


def test_an_unencrypted_connection_needs_starttls(corp, monkeypatch):
    monkeypatch.setattr(corp, "LDAP_URL", "ldap://localhost")
    with pytest.raises(directory.Unavailable):  # the domain refuses passwords in the clear
        directory.sign_in("alice", "Alice-pass-1!")
    monkeypatch.setattr(corp, "LDAP_STARTTLS", True)
    assert directory.sign_in("alice", "Alice-pass-1!")
