"""Settings, all from environment variables."""

import json
import os

DATABASE_URL = os.environ.get(
    "BATONLANE_DATABASE_URL", "postgresql://batonlane:batonlane@localhost:5432/batonlane"
)
ADMIN_TOKEN = os.environ.get("BATONLANE_ADMIN_TOKEN", "")
PUBLIC_URL = os.environ.get("BATONLANE_PUBLIC_URL", "").rstrip("/")
WEBHOOK_URL = os.environ.get("BATONLANE_WEBHOOK_URL", "")
SKILL_DIR = os.environ.get("BATONLANE_SKILL_DIR", "")
TICK_SECONDS = float(os.environ.get("BATONLANE_TICK_SECONDS", "5"))
POOL_SIZE = int(os.environ.get("BATONLANE_DB_POOL", "10"))

# Tell people about a step that has waited this long for them, and again after twice, four times... as long. 0 is off.
REMIND_HOURS = float(os.environ.get("BATONLANE_REMIND_HOURS", "24"))

MAX_LEASE_SECONDS = 24 * 3600
# One uploaded or attached file. Files are in the database, so something much larger is better kept as a link.
MAX_ARTIFACT_BYTES = int(float(os.environ.get("BATONLANE_MAX_FILE_MB", "25")) * 1024 * 1024)
MAX_WAITING_UPLOADS = 200  # of one person: uploaded, and not used for anything yet
MAX_WAIT_SECONDS = 25

# --- signing in with the company directory. Off until BATONLANE_LDAP_URL is set. ---
LDAP_URL = os.environ.get("BATONLANE_LDAP_URL", "")  # ldaps://ldap.example.com, or ldap:// with STARTTLS
LDAP_STARTTLS = os.environ.get("BATONLANE_LDAP_STARTTLS", "") == "1"
LDAP_CA_FILE = os.environ.get("BATONLANE_LDAP_CA_FILE", "")
LDAP_BIND_DN = os.environ.get("BATONLANE_LDAP_BIND_DN", "")  # the account that looks people up
LDAP_BIND_PASSWORD = os.environ.get("BATONLANE_LDAP_BIND_PASSWORD", "")
LDAP_BASE_DN = os.environ.get("BATONLANE_LDAP_BASE_DN", "")
LDAP_AD = (
    os.environ.get("BATONLANE_LDAP_TYPE", "").lower() == "ad"
)  # Active Directory: other defaults, nested groups
# The long number asks Active Directory for accounts that are not disabled.
AD_USERS = "(&(objectCategory=person)(objectClass=user)(!(userAccountControl:1.2.840.113556.1.4.803:=2)))"
LDAP_USER_ATTR = os.environ.get("BATONLANE_LDAP_USER_ATTR") or ("sAMAccountName" if LDAP_AD else "uid")
LDAP_USER_FILTER = os.environ.get("BATONLANE_LDAP_USER_FILTER") or (
    AD_USERS if LDAP_AD else "(objectClass=person)"
)
LDAP_NAME_ATTR = os.environ.get("BATONLANE_LDAP_NAME_ATTR") or ("displayName" if LDAP_AD else "cn")
LDAP_GROUP_BASE_DN = os.environ.get("BATONLANE_LDAP_GROUP_BASE_DN", "")  # only where users have no memberOf
# [{"group": "batonlane-leads", "scopes": ["work", "approve"], "projects": ["alpha"]}]. "*" is everyone.
LDAP_ROLES = json.loads(
    os.environ.get("BATONLANE_LDAP_ROLES")
    or '[{"group": "*", "scopes": ["work", "approve"], "projects": ["*"]}]'
)
SESSION_HOURS = float(os.environ.get("BATONLANE_SESSION_HOURS", "12"))
AGENT_TOKEN_DAYS = float(os.environ.get("BATONLANE_AGENT_TOKEN_DAYS", "90"))

# --- everyone's skills: a git repository that Batonlane pulls itself, or else a folder on the server ---
CATALOG_GIT = os.environ.get("BATONLANE_CATALOG_GIT", "")  # https://git.example.com/ai/skills.git
CATALOG_GIT_REF = os.environ.get(
    "BATONLANE_CATALOG_GIT_REF", ""
)  # a branch or tag. Empty is the default branch
CATALOG_GIT_USER = os.environ.get(
    "BATONLANE_CATALOG_GIT_USER", "oauth2"
)  # most servers take any name with a token
CATALOG_GIT_TOKEN = os.environ.get("BATONLANE_CATALOG_GIT_TOKEN", "")  # one that may only read
CATALOG_DIR = os.environ.get("BATONLANE_CATALOG_DIR", "")
CATALOG_SECONDS = float(os.environ.get("BATONLANE_CATALOG_SECONDS", "60"))

# --- the model that interviews people. Without a URL, Batonlane asks a fixed list of questions instead. ---
LLM_URL = os.environ.get("BATONLANE_LLM_URL", "").rstrip("/")  # an OpenAI-compatible base, ending in /v1
LLM_MODEL = os.environ.get("BATONLANE_LLM_MODEL", "")
# Which of OpenAI's two interfaces to use when the model gets tools: chat or responses. OpenAI's own newer models take
# tools only through the second one. auto: the one that this model needs, going by its name.
LLM_API = os.environ.get("BATONLANE_LLM_API", "auto").lower()
LLM_API_KEY = os.environ.get("BATONLANE_LLM_API_KEY", "")
LLM_HEADERS = json.loads(os.environ.get("BATONLANE_LLM_HEADERS") or "{}")
LLM_FORMAT = os.environ.get("BATONLANE_LLM_FORMAT", "json_object")  # json_schema, json_object or none
LLM_EXTRA = json.loads(os.environ.get("BATONLANE_LLM_EXTRA") or "{}")  # added to every request body
LLM_TIMEOUT = float(os.environ.get("BATONLANE_LLM_TIMEOUT", "120"))
LLM_CONCURRENCY = int(os.environ.get("BATONLANE_LLM_CONCURRENCY", "16"))
LLM_PER_PERSON = int(os.environ.get("BATONLANE_LLM_PER_PERSON", "2"))  # for one person, on all servers
# Another server takes over the work of one that did not say for this long that it is alive.
ALIVE_SECONDS = float(os.environ.get("BATONLANE_ALIVE_SECONDS", "30"))
QUEUE_SECONDS = 1.0  # how often a server with a free place looks for work that another one queued
LLM_MAX_SKILLS = int(os.environ.get("BATONLANE_LLM_MAX_SKILLS", "80"))  # how many skills one prompt describes
# auto: look things up with tools before asking, if the model can call tools. off: one plain answer per turn.
LLM_TOOLS = os.environ.get("BATONLANE_LLM_TOOLS", "auto").lower()
LLM_MAX_CALLS = int(os.environ.get("BATONLANE_LLM_MAX_CALLS", "8"))  # calls to the model for one question

# --- running steps on the web page ---
CONNECTIONS_FILE = os.environ.get("BATONLANE_CONNECTIONS_FILE", "")  # see examples/connections.yaml
# A private key in PEM format, RSA or P-256. Batonlane signs with it who is calling, for connections with that identity.
SIGNING_KEY_FILE = os.environ.get("BATONLANE_SIGNING_KEY_FILE", "")
RUN_CONCURRENCY = int(
    os.environ.get("BATONLANE_RUN_CONCURRENCY", "16")
)  # steps a server thinks about at a time
RUN_MAX_CALLS = int(
    os.environ.get("BATONLANE_RUN_MAX_CALLS", "30")
)  # to the model, before it asks the person
# Show the model's words while it writes them. 0 for a gateway that cannot stream.
LLM_STREAM = os.environ.get("BATONLANE_LLM_STREAM", "1") != "0"
RUN_OPEN = int(os.environ.get("BATONLANE_RUN_OPEN", "5"))  # steps one person may have open on the web page
RUN_WAIT_HOURS = float(
    os.environ.get("BATONLANE_RUN_WAIT_HOURS", "4")
)  # for the person, then the step is given back
RUN_HISTORY = int(
    os.environ.get("BATONLANE_RUN_HISTORY", "200000")
)  # characters before old results are shortened
CALL_SECONDS = float(os.environ.get("BATONLANE_CALL_SECONDS", "120"))  # for one call to a connection

# A folder with your own guides for Batonlane's agent: interview/NAME/SKILL.md and workstation/NAME/SKILL.md. One with
# the name of a built-in guide replaces it.
GUIDES_DIR = os.environ.get("BATONLANE_GUIDES_DIR", "")
# Equipment that the interviewer may look up: a YAML list of `name` and `description`, see examples/equipment.yaml.
# Without it, the interviewer has no such tool.
EQUIPMENT_FILE = os.environ.get("BATONLANE_EQUIPMENT_FILE", "")
# Before a step is finished, read its handoff once for what the next step would miss. 0 turns it off.
CHECK_HANDOFFS = os.environ.get("BATONLANE_CHECK_HANDOFFS", "1") != "0"
