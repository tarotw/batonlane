#!/usr/bin/env python3
"""Install the Batonlane skill for Claude Code, Codex and OpenCode.

    curl -fsSL https://<batonlane server>/install.py | python3 -

The files go to ~/.agents/skills/batonlane-tickets, which Codex and OpenCode read. Claude Code reads
~/.claude/skills/batonlane-tickets, which becomes a link to it, or a copy where links are not allowed.
OpenCode also gets the command /batonlane, because it does not show skills when you type a slash.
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

URL = "@BATONLANE_URL@"
MARK = "<!-- Written by Batonlane's installer, which replaces it on every update. -->"
COMMAND = f"""---
description: "Batonlane: what is next, start a workflow, or how it works"
---
{MARK}
Use the batonlane-tickets skill for this. What the user wants: $ARGUMENTS

If nothing stands after "What the user wants:", run its `guide` command and tell the user in their own language what
waits for them, which workflows they can start, and what they can say.
"""


def main():
    url = os.environ.get("BATONLANE_URL") or URL
    if url.startswith("@"):
        sys.exit("Download this script from your Batonlane server, or set BATONLANE_URL.")
    data = urllib.request.urlopen(url.rstrip("/") + "/skill.tar.gz", timeout=30).read()
    home = Path(os.environ.get("BATONLANE_INSTALL_HOME") or Path.home())
    main_dir, claude_dir = (
        home / ".agents/skills/batonlane-tickets",
        home / ".claude/skills/batonlane-tickets",
    )
    main_dir.parent.mkdir(parents=True, exist_ok=True)
    claude_dir.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=main_dir.parent.parent) as tmp:
        with tarfile.open(fileobj=io.BytesIO(data)) as tar:
            for m in tar.getmembers():
                parts = Path(m.name).parts
                if not (m.isfile() or m.isdir()) or parts[0] != "batonlane-tickets" or ".." in parts:
                    sys.exit(f"unexpected entry in the archive: {m.name}")
            tar.extractall(tmp)
        remove(main_dir)
        shutil.move(str(Path(tmp) / "batonlane-tickets"), str(main_dir))
    remove(claude_dir)
    try:
        claude_dir.symlink_to(main_dir, target_is_directory=True)
    except OSError:
        shutil.copytree(main_dir, claude_dir)
    command = opencode_command(home)
    remember(url)
    script = main_dir / "scripts" / "batonlane.py"
    print(
        f"Installed the batonlane-tickets skill.\n  {main_dir}  (Codex, OpenCode)\n  {claude_dir}  (Claude Code)"
    )
    print(
        f"  {command}  (the command /batonlane in OpenCode)"
        if command
        else "  /batonlane in OpenCode: left as it is"
    )
    rules = json.dumps([f"Bash(python3 {x} *)" for x in allowed(claude_dir)])
    print(
        "To stop Claude Code asking about each command, add these to permissions.allow in ~/.claude/settings.json:"
    )
    print(f"  {rules}")
    print("Codex blocks the network by default. Its settings are in references/setup.md, next to SKILL.md.")
    print(f'Next, log in:\n  {Path(sys.executable).name} "{script}" login --url {url}')
    print("Then open a new session of your tool. Skills and commands are read when it starts.")


def remember(url):
    """The server's address, so that an agent can start the login by itself. A login that is there already stays."""
    folder = Path(os.environ.get("BATONLANE_STATE_DIR") or Path.home() / ".batonlane")
    try:
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        with open(folder / "config.json", "x", encoding="utf-8") as f:
            json.dump({"url": url.rstrip("/")}, f)
    except OSError:
        pass


def opencode_command(home):
    """Where the command was written. None if there is one that somebody else wrote, or the folder is closed."""
    if os.environ.get(
        "BATONLANE_INSTALL_HOME"
    ):  # a project keeps its commands in another place than a person
        base = home / ".opencode"
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME") or home / ".config") / "opencode"
    path = base / "commands" / "batonlane.md"
    try:
        if path.exists() and MARK not in path.read_text(encoding="utf-8"):
            return None
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(COMMAND, encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None
    return path


def allowed(claude_dir):
    """Claude Code compares commands as text, and it may write the script's path with or without the ~."""
    full = (claude_dir / "scripts" / "batonlane.py").as_posix()
    return ["~/.claude/skills/batonlane-tickets/scripts/batonlane.py", full]


def remove(path):
    if path.is_symlink() or path.is_file():
        path.unlink()
    elif path.exists():
        shutil.rmtree(path)


if __name__ == "__main__":
    main()
