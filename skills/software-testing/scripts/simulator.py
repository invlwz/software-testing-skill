"""Lease a registered iOS simulator for one foreground test or create a disposable one."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import uuid
from contextlib import ExitStack, contextmanager, suppress

ROOT = Path.home() / ".local" / "state" / "blinkqa" / "simulators"
POOL = ROOT / "pool.json"
STOP = (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)


def sim(*args):
    return subprocess.check_output(["xcrun", "simctl", *args], text=True, timeout=90).strip()


def inventory():
    return {d["udid"]: dict(d, runtime=r)
            for r, devices in json.loads(sim("list", "devices", "-j"))["devices"].items()
            if r.startswith("com.apple.CoreSimulator.SimRuntime.iOS-") for d in devices}


def identity(d):
    return [d["name"], d["deviceTypeIdentifier"], d["runtime"]]


def pool():
    return json.loads(POOL.read_text()) if POOL.exists() else {}


def write(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    tmp.replace(path)


@contextmanager
def lock(key):
    with (ROOT / (key + ".lock")).open("a") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError(f"Lease busy: {key}") from None
        yield handle.fileno()


def udid(value):
    return str(uuid.UUID(value)).upper()


def pending(key):
    return ROOT / ("temporary-" + key + ".json")


def register(keys):
    with lock("pool"), ExitStack() as leases:
        devices, saved = inventory(), pool()
        for key in dict.fromkeys(keys):
            leases.enter_context(lock(key))
            d = devices.get(key)
            if not d or not d["isAvailable"] or d["state"] != "Shutdown" or pending(key).exists() or d["name"].startswith("BlinkQA-temp-"):
                raise RuntimeError(f"Expected an available, shut down dedicated device: {key}")
            saved[key] = identity(d)
        write(POOL, saved)


def select(args, stack):
    devices, saved = inventory(), pool()
    blocked = []
    for key, info in saved.items():
        if args.udid and args.udid != key:
            continue
        if (args.model and args.model != info[1]) or (args.runtime and args.runtime != info[2]):
            continue
        if args.fresh:
            break
        d = devices.get(key)
        if d and identity(d) == info and d["isAvailable"] and d["state"] == "Shutdown":
            try:
                fd = stack.enter_context(lock(key))
            except RuntimeError:
                blocked.append(key)
                continue
            return key, info, False, fd
        blocked.append(key)
    if blocked and not args.allow_temp:
        raise RuntimeError(f"Dedicated device busy, missing or changed: {blocked}")
    if args.udid or not (args.fresh or args.allow_temp) or not (args.model and args.runtime):
        raise RuntimeError("No eligible device. Temporary creation requires explicit permission, type and runtime.")
    if not (args.runtime.startswith("com.apple.CoreSimulator.SimRuntime.iOS-")
            and args.model.startswith("com.apple.CoreSimulator.SimDeviceType.")):
        raise RuntimeError("Use full iOS runtime and device type IDs")
    info = ["BlinkQA-temp-" + uuid.uuid4().hex, args.model, args.runtime]
    key = udid(sim("create", *info))
    fd = stack.enter_context(lock(key))
    try:
        write(pending(key), info)
    except OSError:
        # A full disk may prevent journaling a newly created device.
        d = inventory().get(key)
        if d and identity(d) == info and d["state"] == "Shutdown" and key not in pool():
            sim("delete", key)
        raise
    return key, info, True, fd


def release(key, info, temporary):
    d = inventory().get(key)
    if d:
        if identity(d) != info:
            raise RuntimeError(f"Identity changed, refusing cleanup: {key}")
        if temporary and (key in pool() or not info[0].startswith("BlinkQA-temp-")
                          or json.loads(pending(key).read_text()) != info):
            raise RuntimeError(f"Unverified temporary device: {key}")
        if d["state"] != "Shutdown":
            sim("shutdown", key)
        if temporary:
            current = inventory().get(key)
            if not current or current["state"] != "Shutdown" or identity(current) != info or key in pool():
                raise RuntimeError(f"Device changed before removal: {key}")
            sim("delete", key)
    after = inventory().get(key)
    if temporary:
        if after:
            raise RuntimeError(f"Temporary device still present: {key}")
        pending(key).unlink()
    elif not after or after["state"] != "Shutdown":
        raise RuntimeError(f"Dedicated device did not shut down: {key}")
    print("Removed temporary device" if temporary else "Returned dedicated device", key, file=sys.stderr)


def run(args, command):
    # Defer cancellation during creation and cleanup so the returned UDID is never lost.
    stop = []

    def cancel(sig, frame):
        stop.append(sig)

    for sig in STOP:
        signal.signal(sig, cancel)
    with ExitStack() as stack:
        key, info, temporary, fd = select(args, stack)
        if not temporary:
            d = inventory().get(key)
            if not d or identity(d) != info or d["state"] != "Shutdown" or not d["isAvailable"]:
                raise RuntimeError(f"Device status changed: {key}")
        try:
            print("BLINKQA_UDID=" + key, file=sys.stderr, flush=True)
            if not stop:
                child = subprocess.Popen(command, env=dict(os.environ, BLINKQA_UDID=key),
                                         start_new_session=True, pass_fds=(fd,))
                while not stop:
                    try:
                        code = child.wait(timeout=0.25)
                        break
                    except subprocess.TimeoutExpired:
                        pass
                if stop and child.poll() is None:
                    with suppress(ProcessLookupError):
                        os.killpg(child.pid, signal.SIGTERM)
                    try:
                        child.wait(timeout=8)
                    except subprocess.TimeoutExpired:
                        with suppress(ProcessLookupError):
                            os.killpg(child.pid, signal.SIGKILL)
                        child.wait()
        finally:
            release(key, info, temporary)
    return 128 + stop[0] if stop else code


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("list")
    sub.add_parser("register").add_argument("keys", type=udid, nargs="+")
    sub.add_parser("recover").add_argument("key", type=udid)
    test = sub.add_parser("run")
    test.add_argument("--udid", type=udid)
    test.add_argument("--type", dest="model")
    test.add_argument("--runtime")
    mode = test.add_mutually_exclusive_group()
    mode.add_argument("--allow-temp", action="store_true")
    mode.add_argument("--fresh", action="store_true")
    test.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
    if args.action == "list":
        devices = inventory()
        for key, info in pool().items():
            d = devices.get(key)
            state = d["state"] if d and identity(d) == info and d["isAvailable"] else "Check identity"
            print(key, state, *info)
        for path in ROOT.glob("temporary-*.json"):
            print("Temporary lease or recovery pending:", path.stem[10:], *json.loads(path.read_text()))
    elif args.action == "register":
        register(args.keys)
    elif args.action == "recover":
        with lock(args.key):
            release(args.key, json.loads(pending(args.key).read_text()), True)
    else:
        if args.udid and (args.fresh or args.allow_temp):
            parser.error("Cannot combine --udid and temporary allocation")
        if args.command[:1] != ["--"] or len(args.command) < 2:
            parser.error("run requires -- COMMAND")
        return run(args, args.command[1:])


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        sys.exit(str(exc))
