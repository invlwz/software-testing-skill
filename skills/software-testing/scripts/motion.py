"""Resolve a run's Motion choice. Only explicit project saves change preferences."""

import argparse
import hashlib
import os
import sys
import tempfile
from pathlib import Path


def preference_file(project):
    root = Path(project).expanduser().resolve(strict=True)
    if not root.is_dir():
        raise ValueError("Use the project root directory")
    if sys.platform == "darwin":
        # resolve() can retain caller spelling on case- or normalization-insensitive volumes.
        import fcntl

        fd = os.open(root, getattr(os, "O_EVTONLY", os.O_RDONLY))
        try:
            path = fcntl.fcntl(fd, fcntl.F_GETPATH, bytes(1024)).split(b"\0", 1)[0]
        finally:
            os.close(fd)
    else:
        path = os.fsencode(os.path.normcase(root))
    key = hashlib.sha256(path).hexdigest()
    return Path.home() / ".config" / "blinkqa" / "motion" / (key + ".txt")


def resolve(project=None, override=None):
    if override is not None:
        if override not in ("on", "off"):
            raise ValueError("Motion must be on or off")
        return override
    if project is None:
        return "ask"
    path = preference_file(project)
    try:
        choice = path.read_text(encoding="utf-8").strip()
    except (FileNotFoundError, UnicodeDecodeError):
        return "ask"
    return choice if choice in ("on", "off") else "ask"


def save(project, choice):
    path = preference_file(project)
    if choice is None:
        path.unlink(missing_ok=True)
        return
    if choice not in ("on", "off"):
        raise ValueError("Motion must be on or off")
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp.write((choice + "\n").encode())
    try:
        os.replace(tmp.name, path)
    finally:
        Path(tmp.name).unlink(missing_ok=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path, help="shared project root across platforms")
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--save", choices=("on", "off"))
    actions.add_argument("--clear", action="store_true")
    args = parser.parse_args()
    try:
        if args.clear or args.save:
            save(args.project, args.save)
        print(resolve(args.project))
    except (OSError, ValueError) as error:
        parser.error(str(error))
