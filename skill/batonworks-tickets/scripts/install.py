#!/usr/bin/env python3
"""Install the Batonworks skill for Claude Code, Codex and OpenCode.

    curl -fsSL https://<batonworks server>/install.py | python3 -

The files go to ~/.agents/skills/batonworks-tickets, which Codex and OpenCode read. Claude Code reads
~/.claude/skills/batonworks-tickets, which becomes a link to it, or a copy where links are not allowed.
"""

import io
import json
import os
import shutil
import sys
import tarfile
import tempfile
import urllib.request
from pathlib import Path

URL = "@BATONWORKS_URL@"


def main():
    url = os.environ.get("BATONWORKS_URL") or URL
    if url.startswith("@"):
        sys.exit("Download this script from your Batonworks server, or set BATONWORKS_URL.")
    data = urllib.request.urlopen(url.rstrip("/") + "/skill.tar.gz", timeout=30).read()
    home = Path(os.environ.get("BATONWORKS_INSTALL_HOME") or Path.home())
    main_dir, claude_dir = (
        home / ".agents/skills/batonworks-tickets",
        home / ".claude/skills/batonworks-tickets",
    )
    main_dir.parent.mkdir(parents=True, exist_ok=True)
    claude_dir.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=main_dir.parent.parent) as tmp:
        with tarfile.open(fileobj=io.BytesIO(data)) as tar:
            for m in tar.getmembers():
                parts = Path(m.name).parts
                if not (m.isfile() or m.isdir()) or parts[0] != "batonworks-tickets" or ".." in parts:
                    sys.exit(f"unexpected entry in the archive: {m.name}")
            tar.extractall(tmp)
        remove(main_dir)
        shutil.move(str(Path(tmp) / "batonworks-tickets"), str(main_dir))
    remove(claude_dir)
    try:
        claude_dir.symlink_to(main_dir, target_is_directory=True)
    except OSError:
        shutil.copytree(main_dir, claude_dir)
    script = main_dir / "scripts" / "batonworks.py"
    print(
        f"Installed the batonworks-tickets skill.\n  {main_dir}  (Codex, OpenCode)\n  {claude_dir}  (Claude Code)"
    )
    rules = json.dumps([f"Bash(python3 {x} *)" for x in allowed(claude_dir)])
    print(
        "To stop Claude Code asking about each command, add these to permissions.allow in ~/.claude/settings.json:"
    )
    print(f"  {rules}")
    print("Codex blocks the network by default. Its settings are in references/setup.md, next to SKILL.md.")
    print(f'Next, log in:\n  {Path(sys.executable).name} "{script}" login --url {url}')


def allowed(claude_dir):
    """Claude Code compares commands as text, and it may write the script's path with or without the ~."""
    full = (claude_dir / "scripts" / "batonworks.py").as_posix()
    return ["~/.claude/skills/batonworks-tickets/scripts/batonworks.py", full]


def remove(path):
    if path.is_symlink() or path.is_file():
        path.unlink()
    elif path.exists():
        shutil.rmtree(path)


if __name__ == "__main__":
    main()
