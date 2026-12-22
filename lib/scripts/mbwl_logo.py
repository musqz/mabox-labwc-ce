"""The logo of the bar, menus and conkies: square MUS (dark or light), Solar MUS or your own SVG.

[logo] style = square (default) | light | solar | custom in mbwl.conf. mbwl-colors writes the MUS files.
"""
import glob
import os
import re
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import mbwl_conf  # noqa: E402

LABELS = {"square": "Square", "light": "Square light", "solar": "Solar", "custom": "Custom"}
SOLAR = """<svg xmlns="http://www.w3.org/2000/svg" width="256" height="256" viewBox="0 0 22 22">
  <defs>
  <linearGradient id="g" x1="11" y1="22" x2="11" y2="0" gradientUnits="userSpaceOnUse">
    <stop stop-color="{lo}"/>
    <stop offset="1" stop-color="{hi}"/></linearGradient>
  <mask id="m" maskUnits="userSpaceOnUse" x="0" y="0" width="22" height="22">
  <rect x="3" y="3" width="16" height="7.6" rx="1.2" fill="white"/>
  <rect x="7" y="5.8" width="1.6" height="5" fill="black"/>
  <rect x="13.4" y="5.8" width="1.6" height="5" fill="black"/>
  <rect x="10.2" y="2.9" width="1.6" height="3.2" fill="black"/>
  <rect x="3" y="12" width="7.5" height="7" rx="1.2" fill="white"/>
  <rect x="5.95" y="11.9" width="1.6" height="5" fill="black"/>
  <rect x="11.5" y="12" width="7.5" height="7" rx="1.2" fill="white"/>
  <rect x="14.2" y="13.8" width="4.9" height="1.2" fill="black"/>
  <rect x="11.4" y="16" width="4.9" height="1.2" fill="black"/>
  </mask>
  </defs>
  <path opacity="{opacity}" d="M0 11C0 5.81 0 3.22 1.61 1.61C3.22 0 5.81 0 11 0C16.19 0 18.78 0 20.39 1.61C22 3.22 22 5.81 22 11C22 16.19 22 18.78 20.39 20.39C18.78 22 16.19 22 11 22C5.81 22 3.22 22 1.61 20.39C0 18.78 0 16.19 0 11Z" fill="{tile}"/>
  <rect width="22" height="22" fill="{letters}" mask="url(#m)"/>
  </svg>
"""

SQUARE = """<svg xmlns="http://www.w3.org/2000/svg" width="256" height="256" viewBox="0 0 256 256">
  <rect x="0" y="0" width="256" height="256" fill="{back}"/>
  <rect x="16" y="16" width="224" height="104" fill="{accent}"/>
  <rect x="77.92" y="57.6" width="24" height="62.4" fill="{back}"/>
  <rect x="154.08" y="57.6" width="24" height="62.4" fill="{back}"/>
  <rect x="116.0" y="16" width="24" height="39.52" fill="{back}"/>
  <rect x="16" y="136" width="104" height="104" fill="{accent}"/>
  <rect x="56.0" y="136" width="24" height="76.96" fill="{back}"/>
  <rect x="136" y="136" width="104" height="104" fill="{accent}"/>
  <rect x="173.44" y="154.16" width="66.56" height="24" fill="{back}"/>
  <rect x="136" y="197.84" width="66.56" height="24" fill="{back}"/>
</svg>
"""


def custom_file() -> str:
    data = os.environ.get("XDG_DATA_HOME", os.path.expanduser("~/.local/share"))
    return os.path.join(data, "musbox", "logo-custom.svg")


def data_dir() -> str:
    return os.path.dirname(custom_file())


def logo_file(name: str) -> str:
    return custom_file() if name == "custom" else os.path.join(data_dir(), f"logo-{name}.svg")


def _write(dest: str, body: str) -> None:
    os.makedirs(data_dir(), exist_ok=True)
    tmp = f"{dest}.{os.getpid()}.tmp"  # readers must not see a half-written file
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(body)
    os.replace(tmp, dest)


def write_logo(accent: str, fg: str = "", bg: str = "", reverse: bool = False) -> None:
    """fg and bg are picked colors. Without them Solar is orange and the squares are the accent on dark or light grey."""
    solar = [fg or "url(#g)", bg or "url(#g)"]
    squares = {name: [fg or accent, bg or back] for name, back in (("square", "#333333"), ("light", "#eef0f6"))}
    if reverse:
        solar.reverse()
        for colors in squares.values():
            colors.reverse()
        if not (fg or bg):
            solar[0] = "#333333"  # both are the gradient, the letters would vanish
    opacity = "1" if bg or reverse else "0.4"  # the gradient tile is see-through behind gradient letters
    _write(logo_file("solar"), SOLAR.format(lo="#ff2d00", hi="#ffb340", letters=solar[0], tile=solar[1], opacity=opacity))
    for name, (letters, back) in squares.items():
        _write(logo_file(name), SQUARE.format(accent=letters, back=back))


def style() -> str:
    s = mbwl_conf.get("logo", "style", "square")
    return s if s in LABELS else "square"


def path(s: str = "") -> str:
    """The file to show (of style s, else of the chosen style; Square stands in for a missing one), or "" when there is none."""
    own = logo_file(s or style())
    if os.path.isfile(own):
        return own
    square = logo_file("square")
    return square if not s and os.path.isfile(square) else ""


def use(name: str) -> None:
    if name == "custom" and not os.path.isfile(custom_file()):
        raise ValueError("no custom logo yet: mbwl-logo add FILE.svg")
    if name not in LABELS:
        raise ValueError(f"unknown style {name}: use {', '.join(LABELS)}")
    if not os.path.isfile(logo_file(name)):
        try:
            subprocess.run(["mbwl-colors", "refresh"], check=False, capture_output=True, timeout=60)
        except (OSError, subprocess.SubprocessError) as exc:
            raise ValueError(f"could not make the logo: {exc}") from exc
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
