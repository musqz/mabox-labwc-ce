"""User settings of the mbwl tools: ~/.config/musbox/mbwl.conf (INI, one section per tool).

A section falls back to the old per-tool file (bar.conf, wallpaper.conf) for keys mbwl.conf does not set.
"""
import configparser
import os
import re
import subprocess
import sys

LEGACY = {"bar": "bar.conf", "wallpaper": "wallpaper.conf"}


def cfg_dir() -> str:
    return os.path.join(os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config")), "musbox")


def _new() -> configparser.ConfigParser:
    p = configparser.ConfigParser(delimiters=("=",), interpolation=None, strict=False)
    p.optionxform = str
    return p


def _load() -> tuple[configparser.ConfigParser, bool]:
    """The parser and whether the file was readable; a broken file must not stop a tool."""
    p = _new()
    try:
        p.read(os.path.join(cfg_dir(), "mbwl.conf"), encoding="utf-8")
    except (configparser.Error, OSError, UnicodeDecodeError):
        return _new(), False
    return p, True


def section(name: str) -> dict[str, str]:
    out: dict[str, str] = {}
    try:
        for line in open(os.path.join(cfg_dir(), LEGACY[name]), encoding="utf-8"):
            k, sep, v = line.partition("=")
            if sep and k.strip():
                out[k.strip()] = v.strip()
    except (KeyError, OSError, UnicodeDecodeError):
        pass
    p, _ok = _load()
    if p.has_section(name):
        out.update(p[name])
    return out


def get(name: str, key: str, default: str) -> str:
    return section(name).get(key, default)


def save(name: str, values: dict[str, str]) -> None:
    """Replace one section, keep the others. Comments in the file are not kept."""
    path = os.path.join(cfg_dir(), "mbwl.conf")
    p, ok = _load()
    if not ok and os.path.exists(path):
        os.replace(path, path + ".bak")  # keep what the user wrote
        print(f"mbwl: {path} could not be read; moved to {path}.bak", file=sys.stderr)
    if values:
        p[name] = values
    else:
        p.remove_section(name)
    os.makedirs(cfg_dir(), exist_ok=True)
    tmp = f"{path}.{os.getpid()}.tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        p.write(fh)
    os.replace(tmp, path)


def font_families() -> list[str]:
    """Installed font family names that are safe to put in menu lines, css and shell commands."""
    try:
        out = subprocess.run(["fc-list", "--format", "%{family[0]}\\n"], capture_output=True, text=True).stdout
    except OSError:
        return []
    return sorted({f for f in out.splitlines() if re.fullmatch(r"[A-Za-z0-9 _.+-]{1,40}", f)}, key=str.lower)


# waybar redraws the bar's image buttons (logo, wallpaper) on SIGRTMIN+this
BAR_SIGNAL = 8


def refresh_bar_images() -> None:
    subprocess.run(["pkill", f"-RTMIN+{BAR_SIGNAL}", "-x", "waybar"], check=False)


# the generated session lines wait 0.5 s per conky; 0.1 s still paints them all. Other lines stay as they are.
START_SESSION = r'''s=$(sed 's/& sleep \.5$/\& sleep .1/' "$1"); [ -n "$s" ] || exec sh "$1"; exec sh -c "$s" "$1"'''


def restart_conky() -> None:
    """labwc -r shrinks the conky windows and a conky reload loses their text, so start them again like the autostart does.

    Runs detached: the caller must not wait for the pause that new conkies need to get painted.
    """
    session = os.path.expanduser("~/.config/conky/conky-sessionfile")
    if subprocess.run(["pgrep", "-x", "conky"], capture_output=True, check=False).returncode or not os.path.isfile(session):
        return
    script = 'pkill -x conky; for _ in $(seq 30); do pgrep -x conky >/dev/null || break; sleep 0.1; done; pkill -9 -x conky; sleep 1; mbwl-conky pin; ' + START_SESSION
    subprocess.Popen(["sh", "-c", script, "sh", session], start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
