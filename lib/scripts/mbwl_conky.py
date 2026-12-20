"""Clicks on a conky.

usage: mbwl-conky click left      what a left click on the conky under the pointer does
       mbwl-conky which           print the config of the conky under the pointer
       mbwl-conky toggle          stop the conkies, or start the ones in ~/.config/conky/conky-sessionfile (W-c)

Left click: ~/.config/conky/menuscripts/NAME (executable, gets "left"), else NAME.csv as a menu (one line = run it).
NAME is the config file name without .conkyrc, up to "_mb".
leftclick=off in [conky] of mbwl.conf turns it off. A click on anything but a conky does nothing.
"""
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import mbwl_conf  # noqa: E402

CONKY_DIR = os.path.join(os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config")), "conky")


def run(*cmd: str) -> str:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=5, check=False).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def config_under_pointer() -> str:
    """The -c file of the conky under the pointer, "" when the pointer is not over a conky."""
    m = re.search(r"^WINDOW=(\d+)$", run("xdotool", "getmouselocation", "--shell"), re.M)
    if not m:
        return ""
    args = re.findall(r'"([^"]*)"', run("xprop", "-id", m.group(1), "WM_COMMAND"))
    if "conky" not in os.path.basename(args[0] if args else "") or "-c" not in args[:-1]:
        return ""
    path = os.path.expanduser(args[args.index("-c") + 1])
    return path if os.path.isfile(path) else ""


def name_of(config: str) -> str:
    return os.path.basename(config).removesuffix(".conkyrc").split("_mb")[0]


def menu_lines(path: str) -> list[str]:
    try:
        with open(path, encoding="utf-8") as fh:
            return [line.rstrip("\r\n") for line in fh if line.strip() and not line.lstrip().startswith("#")]
    except OSError:
        return []


def left_click(config: str) -> None:
    name = name_of(config)
    if mbwl_conf.get("conky", "leftclick", "on") == "off":
        return
    script = os.path.join(CONKY_DIR, "menuscripts", name)
    csv = script + ".csv"
    if os.path.isfile(script) and os.access(script, os.X_OK):
        subprocess.Popen([script, "left"], start_new_session=True)
    elif (lines := menu_lines(csv)):
        if len(lines) == 1:
            cmd = lines[0].partition(",")[2]
            if cmd:
                subprocess.Popen(["sh", "-c", cmd], start_new_session=True)
        else:
            subprocess.Popen(["mbwl-menu", "--at-pointer", "--csv", csv], start_new_session=True)


def toggle() -> None:
    session = os.path.join(CONKY_DIR, "conky-sessionfile")
    if subprocess.run(["pgrep", "-x", "conky"], capture_output=True, check=False).returncode == 0:
        subprocess.run(["pkill", "-x", "conky"], check=False)
    elif os.path.isfile(session):
        subprocess.Popen(["sh", session], start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        subprocess.run(["notify-send", "Conky", "No " + session], check=False)


def main(argv: list[str]) -> None:
    if argv[:2] == ["click", "left"]:
        config = config_under_pointer()
        if config:
            left_click(config)
    elif argv[:1] == ["toggle"]:
        toggle()
    elif argv[:1] == ["which"]:
        print(config_under_pointer())
    else:
        sys.exit(__doc__)



if __name__ == "__main__":
    main(sys.argv[1:])
