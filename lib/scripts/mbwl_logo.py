"""The Mabox logo of the settings panel, exit menu and bar: a themed style or your own SVG.

[logo] style = ce (default) | square | 3d | circle | custom in mbwl.conf. The themed files in ~/.icons are written by mabox-logo.
"""
import glob
import os
import re
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import mbwl_conf  # noqa: E402

STYLES = {"square": "mabox-logo-square.svg", "3d": "mabox-logo-3d.svg", "circle": "mabox-logo-circle.svg"}
LABELS = {"square": "Square", "3d": "3D", "circle": "Circle", "ce": "CE", "custom": "Custom"}
CE = """<svg xmlns="http://www.w3.org/2000/svg" width="256" height="256">
  <rect width="256" height="256" fill="{surface}"/>
  <path fill="{accent}" d="M80 240H16V16h224v224h-64V80h-16v160H96V80H80z"/>
  <path fill="{surface}" d="M0 0v256h256V0Zm16 16h224v224h-64V80h-16v160H96V80H80v160H16Z"/>
  <rect x="28" y="150" width="200" height="68" rx="6" fill="{surface}"/>
  <text x="128" y="208" font-family="DejaVu Sans, Liberation Sans, Arial, sans-serif" font-size="62" font-weight="700" letter-spacing="6" text-anchor="middle" fill="{accent}">CE</text>
</svg>
"""


def custom_file() -> str:
    data = os.environ.get("XDG_DATA_HOME", os.path.expanduser("~/.local/share"))
    return os.path.join(data, "mabox-labwc-ce", "logo-custom.svg")


def data_dir() -> str:
    return os.path.dirname(custom_file())


def ce_file() -> str:
    return os.path.join(data_dir(), "logo-ce.svg")


def write_ce(accent: str, surface: str) -> None:
    os.makedirs(data_dir(), exist_ok=True)
    tmp = f"{ce_file()}.{os.getpid()}.tmp"  # readers must not see a half-written file
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(CE.format(accent=accent, surface=surface))
    os.replace(tmp, ce_file())


def style() -> str:
    s = mbwl_conf.get("logo", "style", "ce")
    return s if s in LABELS else "ce"


def path(s: str = "") -> str:
    """The file to show (of style s, else of the chosen style; the square logo stands in for a missing one), or "" when there is none."""
    own = {"custom": custom_file(), "ce": ce_file()}.get(s or style(), os.path.join(os.path.expanduser("~/.icons"), STYLES.get(s or style(), "")))
    if os.path.isfile(own):
        return own
    square = os.path.join(os.path.expanduser("~/.icons"), STYLES["square"])
    return square if not s and os.path.isfile(square) else ""


def use(name: str) -> None:
    if name == "custom" and not os.path.isfile(custom_file()):
        raise ValueError("no custom logo yet: mbwl-logo add FILE.svg")
    if name not in LABELS:
        raise ValueError(f"unknown style {name}: use {', '.join(LABELS)}")
    if name == "ce" and not os.path.isfile(ce_file()):
        try:
            subprocess.run(["mbwl-colors", "refresh"], check=False, capture_output=True, timeout=60)
        except (OSError, subprocess.SubprocessError) as exc:
            raise ValueError(f"could not make the CE logo: {exc}") from exc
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
        use("ce")


def pick() -> str:
    """Ask for an SVG; "" when cancelled."""
    try:
        return subprocess.run(["yad", "--file", "--center", "--width=1000", "--height=650", "--title=Logo (SVG)", "--file-filter=SVG | *.svg",
                               f"--filename={os.path.expanduser('~/Pictures')}/"], capture_output=True, text=True, check=False).stdout.strip()
    except OSError as exc:
        raise ValueError("yad is not installed") from exc


def status() -> dict[str, str]:
    return {"style": style(), "custom": "true" if os.path.isfile(custom_file()) else "false"}


# The logo conkies of Mabox name these files; they get the link below instead.
CONKY_DEFAULTS = re.compile(r"(?:~|/[^\s\]}]*?)/\.icons/(?:mabox-community/mabox-logo-square-CE|mabox-logo-square)\.svg")


def conky_link() -> str:
    return os.path.join(data_dir(), "logo-conky.svg")


def sync_conky() -> bool:
    """Point the logo conkies at the logo in use, so they follow the style and the colors. True when a conky file changed."""
    target = path()
    link = conky_link()
    if not target or re.search(r"\s|\]\]|[}$]", link):
        return False
    tmp = f"{link}.{os.getpid()}.tmp"
    try:
        os.makedirs(data_dir(), exist_ok=True)
        if os.path.lexists(tmp):
            os.remove(tmp)
        os.symlink(target, tmp)
        os.replace(tmp, link)
    except OSError:
        return False
    changed = False
    for conf in glob.glob(os.path.expanduser("~/.config/conky/*.conkyrc")):
        try:
            with open(conf, encoding="utf-8") as fh:
                text = fh.read()
            new = CONKY_DEFAULTS.sub(lambda _: link, text)
            if new != text:
                with open(conf, "w", encoding="utf-8") as fh:
                    fh.write(new)
                changed = True
        except OSError:
            pass
    return changed
