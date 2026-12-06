"""Claude homes: a second home (e.g. a USB drive) owns the projects under its scope.

Free: no CLI, no browser. Run: python persian-claude-gui\\test_homes.py
"""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import server  # noqa: E402

FAILS = 0


def check(cond: bool, what: str) -> None:
    global FAILS
    print(("  OK   " if cond else "  FAIL ") + what)
    if not cond:
        FAILS += 1


def transcript(folder: Path, sid: str, cwd: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    line = {"type": "user", "cwd": str(cwd), "sessionId": sid,
            "message": {"role": "user", "content": "hello"}}
    (folder / f"{sid}.jsonl").write_text(json.dumps(line) + "\n", encoding="utf-8")


def reset_cache() -> None:
    server._HOMES_CACHE[:] = [0.0, None]


with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    sys_projects = root / "sys" / ".claude" / "projects"
    drive = root / "drive"
    drive_home = drive / "home"
    sys_proj = root / "work-sys"
    drive_proj = drive / "work" / "app"
    for p in (sys_proj, drive_proj, drive_home / ".claude" / "projects"):
        p.mkdir(parents=True)
    transcript(sys_projects / "sys-key", "s1", sys_proj)
    transcript(drive_home / ".claude" / "projects" / "drive-key", "d1", drive_proj)

    server.PROJECTS_DIR = sys_projects
    server.HISTORY_FILE = root / "sys" / ".claude" / "history.jsonl"
    server.RECENTS_FILE = root / "recents.json"
    server.ARCHIVED_FILE = root / "archived.json"
    server.PINNED_FILE = root / "pinned.json"
    server.NAMES_FILE = root / "names.json"
    server.HOMES_FILE = root / "homes.json"

    print("no homes.json: one home, the old behaviour")
    reset_cache()
    check([h["id"] for h in server.homes()] == ["system"], "only the system home")
    paths = {p["path"] for p in server.list_projects()}
    check(paths == {str(sys_proj)}, "only the system's projects are listed")

    print("a second home with an absolute path")
    server.HOMES_FILE.write_text(json.dumps({"homes": [
        {"id": "usb", "name": "هارد", "home": str(drive_home), "scope": str(drive)},
        {"id": "gone", "name": "x", "home": str(root / "missing")},
    ]}), encoding="utf-8")
    reset_cache()
    check([h["id"] for h in server.homes()] == ["system", "usb"], "a home without .claude is left out")
    check(server.home_for(drive_proj)["id"] == "usb", "a folder under the scope belongs to it")
    check(server.home_for(sys_proj)["id"] == "system", "anything else belongs to the system")
    check(server.home_for(str(drive) + "-other")["id"] == "system", "a sibling with the same prefix is not inside")
    listed = {p["path"]: p["home"] for p in server.list_projects()}
    check(listed == {str(sys_proj): "system", str(drive_proj): "usb"}, "both homes' projects, each tagged")
    check(server.transcript_dir(drive_proj) == drive_home / ".claude" / "projects" / "drive-key",
          "a drive project's transcripts are read from the drive")
    check(server.history_file(drive_proj) == drive_home / ".claude" / "history.jsonl",
          "and its prompt history too")
    check(server.history_file(sys_proj) == server.HISTORY_FILE, "the system keeps HISTORY_FILE")
    env = server.home_env(server.home_for(drive_proj))
    check(env is not None and env["USERPROFILE"] == str(drive_home) and env["HOME"] == str(drive_home)
          and "CLAUDE_CONFIG_DIR" not in env, "a drive chat runs with the drive as its home")
    check(server.home_env(server.home_for(sys_proj)) is None, "a system chat inherits the environment")
    check([h["id"] for h in server.homes_payload()] == ["system", "usb"], "the window gets both groups")

    print("a label that is not mounted")
    server.HOMES_FILE.write_text(json.dumps({"homes": [
        {"id": "usb", "label": "NO-SUCH-LABEL-PCG", "home": "home"}]}), encoding="utf-8")
    reset_cache()
    check([h["id"] for h in server.homes()] == ["system"], "an unplugged drive is simply absent")

print("PASS — homes" if not FAILS else f"FAIL — {FAILS} homes check(s)")
sys.exit(1 if FAILS else 0)
