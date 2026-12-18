import argparse
import os
import signal
import sys

from . import config
from .csvparse import ROOT, dump, parse

CFG_DIR = os.path.join(os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config")), "mabox-labwc-ce")


def read_csv(paths: list[str]) -> dict:
    text = ""
    for p in paths:
        if os.path.exists(p):
            with open(p, encoding="utf-8") as fh:
                text += fh.read() + "\n"
    base = os.path.dirname(paths[0]) if paths else "."
    return parse(text, base)


def toggle(lock: str) -> None:
    """A second call closes the running menu instead of opening another."""
    try:
        with open(lock) as fh:
            pid = int(fh.read())
        os.kill(pid, signal.SIGTERM)
        sys.exit(0)
    except (OSError, ValueError):
        pass
    with open(lock, "w") as fh:
        fh.write(str(os.getpid()))


ap = argparse.ArgumentParser(prog="mbwl-menu")
ap.add_argument("--csv", action="append", help="menu csv; repeat to concatenate")
ap.add_argument("--config", default=os.path.join(CFG_DIR, "mbwl-menurc"))
ap.add_argument("--tag", default=ROOT)
ap.add_argument("--dump", action="store_true", help="print the menu tree and exit")
args = ap.parse_args()

csvs = args.csv or [os.path.expanduser("~/.config/jgmenu/prepend.csv"), os.path.expanduser("~/.config/jgmenu/append.csv")]
menus = read_csv(csvs)
if args.dump:
    print(dump(menus))
    sys.exit(0)

lock = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "mbwl-menu-" + args.tag + ".pid")
toggle(lock)
try:
    from .window import run
    cfg = config.load(args.config)
    config.apply_colors(cfg, os.path.join(CFG_DIR, "colors.conf"))
    run(menus, cfg, args.tag)
finally:
    try:
        os.remove(lock)
    except OSError:
        pass
