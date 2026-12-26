"""Ten teachers who also stand guard.

Every guard runs on its own, needs no account and sends nothing anywhere unless you name a webhook. All of
them read by default; the few that change something say so. They share one report format and exit codes:

  0  nothing at or above the chosen level, and everything could be read
  1  something was found
  2  the guard could not do its work, or not all of it
"""

import argparse
import importlib
import sys
import traceback

NAMES = ("lady-macbeth", "vasantasena", "bottom", "titania", "puck", "hamlet", "laertes", "rosencrantz", "juliet", "nathan")


def main(argv):
    """Run one guard: the name first, then its own arguments."""
    if not argv or argv[0] in ("-h", "--help", "help"):
        print("Usage: securifu guard NAME …\n")
        for name in NAMES:
            text = importlib.import_module("." + name.replace("-", "_"), __name__).__doc__
            print(f"  {name:<14}{text.splitlines()[0]}")
        print("\nsecurifu guard NAME --help shows the details of one guard.")
        return 0 if argv else 2
    name = argv[0].lower()
    if name not in NAMES:
        print(f"There is no guard called {argv[0]}. Choose one of: {', '.join(NAMES)}.", file=sys.stderr)
        return 2
    from .common import CannotRun, plain
    module = importlib.import_module("." + name.replace("-", "_"), __name__)
    parser = argparse.ArgumentParser(prog=f"securifu guard {name}", description=module.__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    module.options(parser)
    rest, command = argv[1:], []
    if "--" in rest and name == "laertes":
        rest, command = rest[:rest.index("--")], rest[rest.index("--") + 1:]
    args = parser.parse_intermixed_args(rest)
    args.command = command
    try:
        return module.run(args)
    except CannotRun as problem:
        print(problem, file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 130
    except Exception as problem:  # noqa: BLE001  A mistake of ours must not look like an answer.
        place = traceback.extract_tb(problem.__traceback__)[-1]
        print(f"{name} could not finish: {type(problem).__name__}, {plain(problem)} ({plain(place.filename)}:{place.lineno}).", file=sys.stderr)
        return 2
