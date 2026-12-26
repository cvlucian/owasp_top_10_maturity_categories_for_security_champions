"""The whole house in one container: the website, the rounds and the running copy in another place."""

import os
import signal
import subprocess
import sqlite3
import sys
import threading
import time
import urllib.request

from .keys import Keys
from .mail import queue
from .store import Store, stamp
from .vault import Overtaken, Place, Vault

OURS = ("SECURIFU_VAULT", "SECURIFU_VAULT_KEY")  # Only this program needs them. Without them, `serve` is just the website.
MONEY = ("SECURIFU_STRIPE_KEY", "SECURIFU_STRIPE_HOOK")  # The rounds read the news from outside, so they do not get the keys for payments.
LATE, LAST = 900, 600  # Seconds without a running copy before the owners get a mail, and how long the last copy is tried when the house closes.


def say(text):
    print(text, flush=True)


def begin(config, vault):
    """Bring the house back, or open it for the first time. When something is not clear, nothing starts and nothing is written over."""
    try:
        at = vault.back(config.data)
    except (OSError, ValueError, KeyError) as problem:
        raise SystemExit(f"The running copy cannot be read, so nothing starts: {problem}") from None
    if at:
        say(f"The house is back as it was at {at}.")
    elif at is None and config.vault_known:
        raise SystemExit("There is no running copy, although this house was open before. Nothing starts, so that nothing is written over.")
    elif at is None and not (config.data / "keys" / "keys.json").exists():
        Keys.make(config.data / "keys")
        say("The house opens for the first time and has new signing keys. They are in the running copy, locked with SECURIFU_VAULT_KEY.")


def _child(without, *words):
    return subprocess.Popen([sys.executable, "-m", "securifu", *words], env={key: value for key, value in os.environ.items() if key not in without})


def _open(port, web, over):
    """Wait until the website answers."""
    line = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for _ in range(240):
        try:
            return line.open(f"http://127.0.0.1:{port}/healthz", timeout=2).status == 200
        except OSError:
            if web.poll() is not None or over.wait(0.25):
                break
    return False


def _warn(config, store, since):
    """Nobody reads a log every day. So the owners get a mail, one a day at most."""
    if config.owners and store.allow("late", 1, 86400):
        for owner in config.owners:
            queue(store, owner, "The running copy of your house is late", f"Since {since} no running copy went out. The house works, but what happens now would be lost if its machine stopped.\n\nLook at the log of the house, and at the place where the copy goes.")


def run(config, host, port, pause=5):
    """Open the house and keep it running until somebody asks us to stop. Returns the exit code."""
    vault, over, keys = Vault(Place(config.vault), config.vault_key), threading.Event(), config.data / "keys" / "keys.json"
    begin(config, vault)
    for name in (signal.SIGTERM, signal.SIGINT):
        signal.signal(name, lambda *_: over.set())
    work, overtaken, store = [_child(OURS, "serve", "--host", host, "--port", str(port))], False, None
    try:
        if _open(port, work[0], over):
            work.append(_child(OURS + MONEY, "rounds"))
            store, seen, rest, late = Store(config.data / "academy.db"), None, 0, None
            while not over.wait(1) and all(child.poll() is None for child in work):
                state = store.one("PRAGMA data_version")[0]
                if state == seen or time.monotonic() < rest:
                    continue
                begun = time.monotonic()
                try:
                    if vault.save(store, keys) is not None:
                        seen, late = state, None
                except (OSError, ValueError, sqlite3.Error) as problem:
                    late = late or (time.monotonic(), stamp())
                    say(f"The running copy is late since {late[1]}: {type(problem).__name__} {problem}")
                    if time.monotonic() - late[0] > LATE:
                        _warn(config, store, late[1])
                rest = time.monotonic() + max(pause, 10 * (time.monotonic() - begun))  # A large house is copied less often.
    except Overtaken:
        overtaken = True
    finally:
        for child in work:
            child.terminate()
        for child in work:
            try:
                child.wait(25)
            except subprocess.TimeoutExpired:
                child.kill()
    if overtaken:
        say("Another house writes the running copy now, so this one is closed.")
        return 3
    if store:
        until = time.monotonic() + LAST
        while time.monotonic() < until:
            try:
                if vault.save(store, keys) is not None:
                    say("The running copy is complete. The house is closed.")
                    break
                say("The keys are just being changed. The last running copy waits for that.")
            except Overtaken:
                return 3
            except (OSError, ValueError, sqlite3.Error) as problem:
                say(f"The last running copy does not go out yet: {type(problem).__name__} {problem}")
            time.sleep(2)
    return 0 if over.is_set() else 1
