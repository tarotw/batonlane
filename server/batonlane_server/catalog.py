"""The skills that can be used in a workflow.

They come from two places: everyone's shared skills (a git repository in BATONLANE_CATALOG_GIT or a folder in
BATONLANE_CATALOG_DIR, any depth, one SKILL.md per skill), and skills that people publish from their own
machine. When both have the same name, the shared one wins.
"""

import io
import logging
import math
import os
import re
import subprocess
import tarfile
import tempfile
import threading
from pathlib import Path
from urllib.parse import urlsplit

import yaml
from psycopg.types.json import Jsonb

from . import config, db
from .errors import Forbidden, Invalid, NotFound
from .service import SKILL_VERSION, Actor, _event

NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,99}")
MAX_BODY, MAX_SKILLS, MAX_ARCHIVE = 200_000, 3000, 50 * 1024 * 1024
LOCK_CATALOG = 710_003
log = logging.getLogger("batonlane")


def parse(body: str) -> dict:
    """Name, description and owner from the front matter of a SKILL.md."""
    m = re.match(r"\ufeff?---\s*\n(.*?)\n---\s*(\n|$)", body, re.DOTALL)
    if not m:
        raise Invalid("no front matter: a SKILL.md starts with --- and has a name and a description")
    try:
        head = yaml.safe_load(m[1])
    except yaml.YAMLError as e:
        raise Invalid(f"the front matter is not valid YAML: {str(e).splitlines()[0]}") from None
    head = head if isinstance(head, dict) else {}
    name, description = str(head.get("name") or ""), " ".join(str(head.get("description") or "").split())
    if not NAME.fullmatch(name):
        raise Invalid("the front matter has no usable name")
    if not description:
        raise Invalid("the front matter has no description, so nobody could tell when to use it")
    extra = head.get("metadata") if isinstance(head.get("metadata"), dict) else {}
    owner = next((str(extra[k]) for k in ("owner", "department", "team", "author") if extra.get(k)), "")
    return {"name": name, "description": description[:2000], "owner": owner[:100]}


def connections(body: str) -> list[str]:
    """What a skill needs to run on the web page: metadata `batonlane-connections: "lab tracker"`."""
    head = yaml.safe_load(re.match(r"\ufeff?---\s*\n(.*?)\n---\s*(\n|$)", body, re.DOTALL)[1])
    extra = head.get("metadata") if isinstance(head.get("metadata"), dict) else {}
    return list(dict.fromkeys(str(extra.get("batonlane-connections") or "").replace(",", " ").split()))


def _scan(root: Path) -> tuple[dict[str, dict], list[str]]:
    found, problems = {}, []
    for folder, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in (".git", "node_modules", "__pycache__"))
        if "SKILL.md" not in files:
            continue
        dirs[:] = []  # whatever is below belongs to this skill
        path = Path(folder).relative_to(root)
        try:
            file = Path(folder) / "SKILL.md"
            if file.is_symlink() or file.stat().st_size > MAX_BODY:
                raise Invalid("SKILL.md is a link, or is too large")
            body = file.read_text(encoding="utf-8").replace("\x00", "")
            skill = parse(body)
        except (Invalid, OSError, UnicodeDecodeError) as e:
            problems.append(f"{path}: {e}")
            continue
        if skill["name"] in found:
            problems.append(f"{path}: '{skill['name']}' is already used by {found[skill['name']]['path']}")
            continue
        # A folder such as team-a/skills/log-parser belongs to team-a, unless the skill says otherwise.
        owner = skill["owner"] or (path.parts[0] if len(path.parts) > 1 else "")
        found[skill["name"]] = {**skill, "owner": owner, "path": str(path), "body": body}
        if len(found) >= MAX_SKILLS:
            problems.append(f"only the first {MAX_SKILLS} skills were read")
            break
    return found, problems[:100]


_checkout: tempfile.TemporaryDirectory | None = None  # every server process has its own
_files = threading.Lock()  # nobody packs a skill while its files are being replaced


def _shared() -> bool:
    return bool(config.CATALOG_GIT or config.CATALOG_DIR)


def _root() -> Path | None:
    if config.CATALOG_GIT:
        return Path(_checkout.name).resolve() if _checkout else None
    return Path(config.CATALOG_DIR).resolve() if config.CATALOG_DIR else None


def _git(*args: str) -> None:
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "LC_ALL": "C"}
    if os.environ.get("SSL_CERT_FILE"):  # one setting for a company CA
        env.setdefault("GIT_SSL_CAINFO", os.environ["SSL_CERT_FILE"])
    if (
        config.CATALOG_GIT_TOKEN
    ):  # through the environment, where no process list shows it, and only for this host
        url = urlsplit(config.CATALOG_GIT)
        env |= {
            "GIT_CONFIG_COUNT": "1",
            "GIT_CONFIG_KEY_0": f"credential.{url.scheme}://{url.netloc.rpartition('@')[2]}.helper",
            "GIT_CONFIG_VALUE_0": '!f() { echo "username=$BATONLANE_CATALOG_GIT_USER"; echo "password=$BATONLANE_CATALOG_GIT_TOKEN"; }; f',
            "BATONLANE_CATALOG_GIT_USER": config.CATALOG_GIT_USER,
            "BATONLANE_CATALOG_GIT_TOKEN": config.CATALOG_GIT_TOKEN,
        }
    try:
        subprocess.run(["git", *args], env=env, check=True, capture_output=True, text=True, timeout=120)
    except subprocess.CalledProcessError as e:
        said = (e.stderr.strip().splitlines() or ["git failed"])[-1]
        raise Invalid(re.sub(r"//[^/@\s]*@", "//", said)) from None
    except subprocess.TimeoutExpired:
        raise Invalid("git did not finish within two minutes") from None


def _pull() -> None:
    global _checkout
    folder = _checkout or tempfile.TemporaryDirectory(prefix="batonlane-catalog-")
    if not _checkout:
        _git("init", "-q", folder.name)
    ref = config.CATALOG_GIT_REF or "HEAD"
    _git("-C", folder.name, "fetch", "-q", "--depth=1", "--no-tags", "--", config.CATALOG_GIT, ref)
    with _files:
        _git("-C", folder.name, "checkout", "-q", "--force", "--detach", "FETCH_HEAD")
        _checkout = folder  # only now there is something to read


def sync() -> int:
    """Read the shared skills again. If they cannot be read, keep what was there."""
    if not _shared():
        return 0
    found, problems = None, []
    try:
        if config.CATALOG_GIT:
            _pull()
        root = _root()
        if root.is_dir():
            found, problems = _scan(root)
        else:
            problems = [f"{root} is not a folder the server can read"]
    except (Invalid, OSError) as e:
        log.warning("reading the skill repository failed: %s", e)
        problems = [f"The skill repository could not be read, so this list may be old: {e}"]
    with db.tx() as c:
        c.execute("SELECT pg_advisory_xact_lock(%s)", (LOCK_CATALOG,))
        for s in (found or {}).values():
            c.execute(
                """INSERT INTO skills(source, name, description, owner, body, path, added_by)
                   VALUES ('folder', %(name)s, %(description)s, %(owner)s, %(body)s, %(path)s, 'folder')
                   ON CONFLICT (source, name) DO UPDATE SET description=excluded.description, owner=excluded.owner,
                     body=excluded.body, path=excluded.path, updated_at=now()
                   WHERE (skills.body, skills.owner, skills.path)
                     IS DISTINCT FROM (excluded.body, excluded.owner, excluded.path)""",
                s,
            )
        if found is not None:
            c.execute("DELETE FROM skills WHERE source='folder' AND name <> ALL(%s)", (list(found),))
        c.execute(
            """INSERT INTO catalog_status(synced_at, problems)
                 VALUES (CASE WHEN %(ok)s THEN now() ELSE to_timestamp(0) END, %(problems)s)
               ON CONFLICT (one) DO UPDATE SET problems=excluded.problems,
                 synced_at=greatest(catalog_status.synced_at, excluded.synced_at)""",
            {"ok": found is not None, "problems": Jsonb(problems)},
        )
    return len(found or {})


def skills() -> list[dict]:
    with db.tx() as c:
        return c.execute(
            f"""SELECT DISTINCT ON (name) name, description, owner, source, added_by, updated_at,
                 {SKILL_VERSION} AS version,
                 source='folder' AS installable FROM skills ORDER BY name, source"""
        ).fetchall()


def overview(actor: Actor) -> dict:
    with db.tx() as c:
        status = c.execute(
            "SELECT nullif(synced_at, to_timestamp(0)) AS synced_at, problems FROM catalog_status"
        ).fetchone()
        active = c.execute("SELECT name, source FROM workflows WHERE state='active' ORDER BY name").fetchall()
    used, gaps = {}, []
    for w in active:
        for s in yaml.safe_load(w["source"])["steps"]:
            if s.get("skill"):
                used.setdefault(s["skill"], []).append(w["name"])
            if s.get("gap"):
                gaps.append({"workflow": w["name"], "step": s["title"], "gap": s["gap"]})
    found = [{**s, "used_by": sorted(set(used.get(s["name"], [])))} for s in skills()]
    return {
        "skills": found,
        "gaps": gaps,
        "missing": sorted(set(used) - {s["name"] for s in found}),
        "folder": _shared(),
        "synced_at": status and status["synced_at"],
        "problems": status["problems"] if status and _shared() else [],
    }


def get(name: str) -> dict:
    with db.tx() as c:
        s = c.execute(
            f"SELECT *, {SKILL_VERSION} AS version FROM skills WHERE name=%s ORDER BY source LIMIT 1", (name,)
        ).fetchone()
    if not s:
        raise NotFound(f"no skill '{name}' in the catalog")
    return s


def publish(actor: Actor, body: str) -> dict:
    """Add someone's own skill. Only the text is kept; its other files stay on their machine."""
    actor.need("work")
    if len(body) > MAX_BODY:
        raise Invalid("this SKILL.md is too large")
    body = body.replace("\x00", "")
    s = parse(body)
    with db.tx() as c:
        c.execute("SELECT pg_advisory_xact_lock(%s)", (LOCK_CATALOG,))
        old = c.execute(
            "SELECT source, added_by FROM skills WHERE name=%s ORDER BY source", (s["name"],)
        ).fetchall()
        if any(o["source"] == "folder" for o in old):
            raise Forbidden(f"'{s['name']}' comes from the shared folder. Change it there")
        if old and old[0]["added_by"] != actor.name:
            raise Forbidden(f"'{s['name']}' was published by {old[0]['added_by']}. Pick another name")
        c.execute(
            """INSERT INTO skills(source, name, description, owner, body, added_by)
               VALUES ('published', %(name)s, %(description)s, %(owner)s, %(body)s, %(by)s)
               ON CONFLICT (source, name) DO UPDATE SET description=excluded.description, owner=excluded.owner,
                 body=excluded.body, updated_at=now()""",
            {**s, "owner": s["owner"] or actor.name, "body": body, "by": actor.name},
        )
        _event(c, None, None, "skill.published", actor, {"name": s["name"]})
    return {"name": s["name"], "description": s["description"]}


def remove(actor: Actor, name: str) -> None:
    actor.need("work")
    with db.tx() as c:
        old = c.execute(
            "SELECT added_by FROM skills WHERE source='published' AND name=%s", (name,)
        ).fetchone()
        if not old:
            raise NotFound(f"no published skill '{name}'")
        if old["added_by"] != actor.name:
            actor.need("approve")
        c.execute("DELETE FROM skills WHERE source='published' AND name=%s", (name,))
        _event(c, None, None, "skill.removed", actor, {"name": name})


def archive(name: str) -> bytes:
    """The whole folder of a skill, so that a colleague who gets a step can install what it needs."""
    s = get(name)
    root = _root()
    if s["source"] != "folder" or not root:
        raise NotFound(f"the server only has the text of '{name}'. Ask {s['added_by']} for its files")
    folder = (root / s["path"]).resolve()
    if not folder.is_relative_to(root) or not folder.is_dir():
        raise NotFound(f"the files of '{name}' are gone from the shared folder")
    total, buf = 0, io.BytesIO()
    with _files, tarfile.open(fileobj=buf, mode="w:gz") as tar:
        for file in sorted(folder.rglob("*")):
            if file.is_symlink() or not file.is_file() or "__pycache__" in file.parts:
                continue
            total += file.stat().st_size
            if total > MAX_ARCHIVE:
                raise Invalid(f"'{name}' is too large to install from here")
            tar.add(file, str(file.relative_to(folder)), recursive=False)
    return buf.getvalue()


def _folder(s: dict) -> Path | None:
    """Where the files of a skill are on this server. None for a published one, which has only its text."""
    root = _root()
    if s["source"] != "folder" or not root:
        return None
    folder = (root / s["path"]).resolve()
    return folder if folder.is_relative_to(root) and folder.is_dir() else None


def files(s: dict) -> list[str]:
    """The files next to a SKILL.md."""
    folder = _folder(s)
    if not folder:
        return []
    with _files:
        found = [
            f
            for f in folder.rglob("*")
            if f.is_file() and not f.is_symlink() and "__pycache__" not in f.parts
        ]
        return sorted(str(f.relative_to(folder)) for f in found if f != folder / "SKILL.md")[:500]


def read_file(s: dict, path: str) -> str:
    if path not in files(s):
        raise NotFound(f"'{s['name']}' has no file {path}")
    with _files:
        file = _folder(s) / path
        if file.stat().st_size > MAX_BODY * 5:
            raise Invalid(f"{path} is too large to read")
        return file.read_text(encoding="utf-8", errors="replace")


# --- finding a skill for a step ---

COMMON = {"the", "and", "for", "with", "use", "when", "this", "that", "from", "into", "user", "skill", "to", "of", "in",
          "on", "it", "is", "or", "an", "as", "by", "使用", "工具", "可以", "時候", "進行"}  # fmt: skip


# People say what they do in one language, and the skill describes itself in the other. These are the words that decide
# which skill fits a step of ordinary work, so that a search also finds something without a model to translate it.
SAME = {
    "spec": "規格", "requirement": "需求", "change": "變更 改動 更動", "compare": "比對 比較 差異", "test": "測試", "plan": "計畫 計劃",
    "case": "案例 用例", "generate": "產生 生成", "write": "撰寫 寫", "report": "報告 報表", "run": "執行 上機 跑", "bench": "上機 實驗室 機台",
    "lab": "實驗室", "log": "日誌 紀錄檔", "triage": "分類 分析", "failure": "失敗 錯誤", "group": "分類 歸類", "cause": "原因", "issue": "問題單 議題",
    "open": "開", "assign": "指派 分派", "review": "審查 審核", "slide": "投影片 簡報", "summary": "摘要 總結", "summarise": "摘要 總結 彙整",
    "translate": "翻譯 翻成", "book": "預約 預定", "booking": "預約", "device": "設備 裝置", "regression": "回歸", "again": "重跑 重新", "existing": "現有 舊",
    "choose": "挑選 挑 選出", "release": "發布 上線 釋出", "note": "說明", "build": "版本 新版", "notify": "通知", "notifier": "通知", "tell": "通知 告知",
    "customer": "客戶", "answer": "回覆 回答", "mail": "寄信 郵件 信件", "personal": "個資", "remove": "移除 拿掉 去除", "anonymizer": "去識別 個資", "name": "姓名 個資",
    "phone": "電話 個資", "duplicate": "重複", "find": "查 找出", "fix": "修好 修復 修正", "verified": "驗證", "verifier": "驗證 確認", "fixed": "修好", "check": "檢查 確認",
    "script": "腳本", "automated": "自動化", "field": "路測 外場", "route": "路線 路徑", "track": "軌跡", "collect": "收集 收 蒐集", "merge": "合併", "upload": "上傳",
    "download": "下載", "flash": "燒錄", "firmware": "韌體", "schedule": "排程", "weekly": "每週 週報", "nightly": "每晚", "chart": "圖表", "diagram": "架構圖 流程圖",
    "server": "伺服器", "meeting": "會議", "coverage": "覆蓋", "risk": "風險", "performance": "效能", "crash": "當機", "trend": "趨勢", "publish": "發布 公開",
}  # fmt: skip
_OTHER = [(zh, en) for en, all_ in SAME.items() for zh in all_.split()]
OLD = re.compile(r"\bdeprecated\b|\bobsolete\b|\bdo not use\b|停用|淘汰|不要再用", re.IGNORECASE)


def words(text: str) -> set[str]:
    """Latin words, and pairs of characters for Chinese, which has no spaces. Common Chinese words count as English too."""
    text = text.lower()
    found = {w[:-1] if len(w) > 3 and w.endswith("s") else w for w in re.findall(r"[a-z0-9]{2,}", text)}
    for run in re.findall(r"[\u3400-\u9fff]+", text):
        found |= {run[i : i + 2] for i in range(len(run) - 1)}
        found |= {en for zh, en in _OTHER if zh in run}
    return found - COMMON


def match(text: str, among: list[dict]) -> list[dict]:
    """The skills that share the most telling words with `text`, best first."""
    want = words(text)
    bags = [(s, words(s["name"]), words(s["description"])) for s in among]
    scored = []
    for s, name, description in bags:
        score = 0.0
        for w in want & (name | description):
            rarity = math.log(1 + len(bags) / sum(w in n or w in d for _, n, d in bags))
            score += rarity * (2 if w in name else 1)
        if OLD.search(s["description"]):
            score *= 0.3
        if score:
            scored.append((score, s))
    return [s for _, s in sorted(scored, key=lambda x: (-x[0], x[1]["name"]))]
