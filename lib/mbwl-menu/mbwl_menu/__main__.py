import argparse
import os
import signal
import subprocess
import sys

from . import config, xdgapps
from .csvparse import ROOT, dump, parse

CFG_DIR = os.path.join(os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config")), "musbox")


def solar_installed() -> bool:
    data = [os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")]
    data += (os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":")
    dirs = [os.path.join(d, "icons") for d in data] + [os.path.expanduser("~/.icons")]
    return any(os.path.isfile(os.path.join(d, "BeautySolar", "index.theme")) for d in dirs)


def read_csv(paths: list[str]) -> dict:
    text = ""
    for p in paths:
        if not os.path.exists(p) and p.startswith(CFG_DIR):  # a config copied before this file existed
            p = "/usr/share/musbox/config" + p[len(CFG_DIR):]
        if os.path.exists(p):
            with open(p, encoding="utf-8") as fh:
                # each file starts in the root menu, whatever tag the previous one ended in
                text += "^tag(root)\n" + fh.read() + "\n"
    base = os.path.dirname(paths[0]) if paths else "."
    return parse(text, base)


def default_csvs() -> list[str]:
    for d in (os.path.join(CFG_DIR, "jgmenu"), os.path.expanduser("~/.config/jgmenu")):
        if os.path.exists(os.path.join(d, "prepend.csv")):
            return [os.path.join(d, "prepend.csv"), os.path.join(d, "append.csv")]
    return []


def header(name: str) -> list:
    """The banner row of mbwl-header, empty when headers are off or the tool is missing."""
    try:
        out = subprocess.run(["mbwl-header", name], capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    return parse(out)[ROOT]


def close(lock: str) -> None:
    try:
        with open(lock) as fh:
            pid = int(fh.read())
        with open(f"/proc/{pid}/cmdline", "rb") as fh:
            ours = b"mbwl_menu" in fh.read()
        if ours:
            os.kill(pid, signal.SIGTERM)
            sys.exit(0)
    except (OSError, ValueError):
        pass


def toggle(lock: str) -> None:
    """A second call closes the running menu instead of opening another."""
    close(lock)
    with open(lock, "w") as fh:
        fh.write(str(os.getpid()))


ap = argparse.ArgumentParser(prog="mbwl-menu")
ap.add_argument("--csv", action="append", help="menu csv; repeat to concatenate")
ap.add_argument("--csv-cmd", help="command whose output is the menu csv")
ap.add_argument("--width", type=int, help="menu width in pixels, instead of menu_width; columns still grow for long titles unless grow is false (a side panel uses panel_width when it is set)")
ap.add_argument("--max-height", type=int, help="tallest column in pixels; longer lists scroll")
ap.add_argument("--center", action="store_true", help="open in the middle of the screen")
ap.add_argument("--side", choices=("left", "right"), help="panel along a screen edge, full height unless panel_height is set")
ap.add_argument("--place", choices=("root", "settings", "exit", "other"), help="open where the user chose for this menu: top (middle, against the bar), center or pointer")
ap.add_argument("--at-pointer", action="store_true", help="open at the mouse pointer")
ap.add_argument("--config", default=os.path.join(CFG_DIR, "mbwl-menurc"))
ap.add_argument("--tag", default=ROOT)
ap.add_argument("--no-search", action="store_true", help="hide the search field")
ap.add_argument("--close", action="store_true", help="close the open menu, never open one")
ap.add_argument("--dump", action="store_true", help="print the menu tree and exit")
args = ap.parse_args()
lock = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "mbwl-menu.pid")
if args.close:
    close(lock)
    sys.exit(0)
start_menu = not (args.csv or args.csv_cmd or args.side)  # only the root menu gets a header

if args.csv_cmd:
    try:
        out = subprocess.run(["sh", "-c", args.csv_cmd], capture_output=True, text=True, timeout=120).stdout
    except subprocess.SubprocessError:
        sys.exit(f"mbwl-menu: {args.csv_cmd} failed or timed out")
    menus = parse(out)
else:
    csvs = args.csv or default_csvs()
    menus = read_csv(csvs)
if any(i.submenu == "settings" for items in menus.values() for i in items) and "settings" not in menus:
    # the settings panel as a submenu of the start menu
    sub = parse(subprocess.run(["mbwl-settings", "--csv", "--no-header"], capture_output=True, text=True).stdout)
    for tag, items in sub.items():
        menus["settings" if tag == ROOT else tag] = [i for i in items if not i.desc.startswith("<<<")]
if "lx-apps" in menus or any(i.submenu == "lx-apps" for items in menus.values() for i in items):
    xdgapps.build(menus)
if args.dump:
    print(dump(menus))
    sys.exit(0)

if not any(menus.values()):
    sys.exit("mbwl-menu: no menu entries found")

toggle(lock)
try:
    from .window import run
    if start_menu and args.tag == ROOT:
        menus[ROOT][:0] = header("start")
    cfg = config.load(args.config)
    config.apply_conf(cfg, os.path.join(CFG_DIR, "mbwl.conf"))  # before the command line, so --width wins, except for a chosen panel_width
    if cfg.get("apps_in_submenu") == "false":
        xdgapps.inline(menus)
    if args.width:
        cfg["menu_width"] = str(args.width)
    if args.side and cfg.get("panel_width"):  # the width chosen in the settings panel beats --width
        cfg["menu_width"] = cfg["panel_width"]
    if args.max_height:
        cfg["menu_max_height"] = str(args.max_height)
    if start_menu:  # it keeps the desktop icons
        cfg["menu_icons"] = "nerd"
    else:  # the other menus show glyphs, or BeautySolar when chosen
        if cfg.get("menu_icons") == "solar" and solar_installed():
            cfg["icon_theme"] = "BeautySolar"
            cfg["glyph_icons"] = "false"
        else:
            cfg["menu_icons"] = "nerd"
            cfg["glyph_icons"] = "true"
    if args.side:
        cfg["menu_side"] = args.side
        if args.csv_cmd == "mbwl-settings --csv":  # each panel has its own height
            cfg["panel_height"] = cfg.get("settings_panel_height", "full")
    if args.no_search:
        cfg["search"] = "false"
    at_pointer = args.at_pointer and not args.center and not args.side
    if args.place and not args.side:
        where = cfg["place_" + args.place]
        at_pointer = where == "pointer"
        if not at_pointer:
            h, v = {"top": ("center", "top"), "bottom": ("center", "bottom"), "left": ("left", "center"), "right": ("right", "center")}.get(where, ("center", "center"))
            cfg.update(menu_halign=h, menu_valign=v)
    elif args.center:
        cfg.update(menu_halign="center", menu_valign="center")
    if not (start_menu or args.csv_cmd == "mbwl-settings --csv"):
        cfg["in_place"] = "false"  # bar and context menus always fly out
    config.apply_colors(cfg, os.path.join(CFG_DIR, "colors.conf"))
    reload = (lambda: parse(subprocess.run(["sh", "-c", args.csv_cmd], capture_output=True, text=True, timeout=30).stdout)) if args.csv_cmd else None
    run(menus, cfg, args.tag, at_pointer, reload)
finally:
    try:
        os.remove(lock)
    except OSError:
        pass
