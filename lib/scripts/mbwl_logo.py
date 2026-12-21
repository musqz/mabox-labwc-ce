"""The Mabox logo of the settings panel, exit menu and bar: a themed style or your own SVG.

[logo] style = square | 3d | circle | custom in mbwl.conf. The themed files in ~/.icons are written by mabox-logo.
"""
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import mbwl_conf  # noqa: E402

STYLES = {"square": "mabox-logo-square.svg", "3d": "mabox-logo-3d.svg", "circle": "mabox-logo-circle.svg"}
LABELS = {"square": "Square", "3d": "3D", "circle": "Circle", "custom": "Custom"}


def custom_file() -> str:
    data = os.environ.get("XDG_DATA_HOME", os.path.expanduser("~/.local/share"))
    return os.path.join(data, "mabox-labwc-ce", "logo-custom.svg")


def style() -> str:
    s = mbwl_conf.get("logo", "style", "square")
    return s if s in LABELS else "square"


def path() -> str:
    """The file to show, or "" when there is none."""
    s = style()
    candidates = [custom_file()] if s == "custom" else []
    candidates += [os.path.join(os.path.expanduser("~/.icons"), STYLES[s if s in STYLES else "square"])]
    return next((p for p in candidates if os.path.isfile(p)), "")


def use(name: str) -> None:
    if name == "custom" and not os.path.isfile(custom_file()):
        raise ValueError("no custom logo yet: mbwl-logo add FILE.svg")
    if name not in LABELS:
        raise ValueError(f"unknown style {name}: use {', '.join(LABELS)}")
    mbwl_conf.save("logo", {"style": name})


def add(src: str) -> None:
    if not (src.lower().endswith(".svg") and os.path.isfile(src)):
        raise ValueError(f"not an .svg file: {src}")
    dest = custom_file()
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    if not os.path.exists(dest) or not os.path.samefile(src, dest):
        shutil.copyfile(src, dest)
    use("custom")


def remove() -> None:
    try:
        os.remove(custom_file())
    except OSError:
        pass
    if style() == "custom":
        use("square")


def pick() -> str:
    """Ask for an SVG; "" when cancelled."""
    out = subprocess.run(["yad", "--file", "--center", "--width=1000", "--height=650", "--title=Logo (SVG)", "--file-filter=SVG | *.svg",
                          f"--filename={os.path.expanduser('~/Pictures')}/"], capture_output=True, text=True, check=False).stdout.strip()
    return out


def status() -> dict[str, str]:
    return {"style": style(), "custom": "true" if os.path.isfile(custom_file()) else "false"}
