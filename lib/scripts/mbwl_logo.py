"""The logo of the settings panel, exit menu and bar: the Musbox sparrow or your own SVG.

[logo] style = musbox (default) | custom in mbwl.conf. mbwl-colors writes the sparrow in the accent color on dark grey.
"""
import glob
import os
import re
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import mbwl_conf  # noqa: E402

LABELS = {"musbox": "Musbox", "custom": "Custom"}
MUS = """<svg xmlns="http://www.w3.org/2000/svg" width="256" height="256" viewBox="0 0 256 256">
  <rect width="256" height="256" rx="34" fill="{accent}"/>
  <rect x="14" y="14" width="228" height="228" rx="22" fill="{surface}"/>
  <clipPath id="c"><rect x="14" y="14" width="228" height="228" rx="22"/></clipPath>
  <g clip-path="url(#c)">
  <path fill="{accent}" d="M131 52C78 52 44 92 44 138C44 156 50 168 58 178C44 196 34 220 30 250H131Z"/>
  <g transform="matrix(-1 0 0 1 256 0)"><path fill="{accent}" d="M131 52C78 52 44 92 44 138C44 156 50 168 58 178C44 196 34 220 30 250H131Z"/></g>
  <path fill="{surface}" d="M50 142C66 132 92 138 112 154C118 168 112 182 100 186C76 190 54 170 50 142Z"/>
  <g transform="matrix(-1 0 0 1 256 0)"><path fill="{surface}" d="M50 142C66 132 92 138 112 154C118 168 112 182 100 186C76 190 54 170 50 142Z"/></g>
  <path fill="{accent}" d="M131 114C110 104 72 102 48 126C68 130 86 152 131 156Z"/>
  <g transform="matrix(-1 0 0 1 256 0)"><path fill="{accent}" d="M131 114C110 104 72 102 48 126C68 130 86 152 131 156Z"/></g>
  <circle cx="86" cy="122" r="18" fill="{surface}"/><circle cx="86" cy="122" r="12" fill="{accent}"/><circle cx="86" cy="122" r="7" fill="{surface}"/>
  <g transform="matrix(-1 0 0 1 256 0)"><circle cx="86" cy="122" r="18" fill="{surface}"/><circle cx="86" cy="122" r="12" fill="{accent}"/><circle cx="86" cy="122" r="7" fill="{surface}"/></g>
  <path fill="{accent}" d="M131 166L110 168C94 184 92 208 104 224C114 220 122 226 131 226Z"/>
  <g transform="matrix(-1 0 0 1 256 0)"><path fill="{accent}" d="M131 166L110 168C94 184 92 208 104 224C114 220 122 226 131 226Z"/></g>
  <path fill="{accent}" stroke="{surface}" stroke-width="5" stroke-linejoin="round" d="M128 128C118 132 108 146 104 154C112 166 120 172 128 176"/>
  <g transform="matrix(-1 0 0 1 256 0)"><path fill="{accent}" stroke="{surface}" stroke-width="5" stroke-linejoin="round" d="M128 128C118 132 108 146 104 154C112 166 120 172 128 176"/></g>
  <path fill="none" stroke="{surface}" stroke-width="3" stroke-linecap="round" d="M108 155Q118 160 128 160"/>
  <g transform="matrix(-1 0 0 1 256 0)"><path fill="none" stroke="{surface}" stroke-width="3" stroke-linecap="round" d="M108 155Q118 160 128 160"/></g>
  </g>
</svg>
"""


def custom_file() -> str:
    data = os.environ.get("XDG_DATA_HOME", os.path.expanduser("~/.local/share"))
    return os.path.join(data, "musbox", "logo-custom.svg")


def data_dir() -> str:
    return os.path.dirname(custom_file())


def logo_file() -> str:
    return os.path.join(data_dir(), "logo-musbox.svg")


def write_logo(accent: str, surface: str) -> None:
    os.makedirs(data_dir(), exist_ok=True)
    tmp = f"{logo_file()}.{os.getpid()}.tmp"  # readers must not see a half-written file
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(MUS.format(accent=accent, surface=surface))
    os.replace(tmp, logo_file())


def style() -> str:
    s = mbwl_conf.get("logo", "style", "musbox")
    return s if s in LABELS else "musbox"


def path(s: str = "") -> str:
    """The file to show (of style s, else of the chosen style; the sparrow stands in for a missing one), or "" when there is none."""
    own = custom_file() if (s or style()) == "custom" else logo_file()
    if os.path.isfile(own):
        return own
    return logo_file() if not s and os.path.isfile(logo_file()) else ""


def use(name: str) -> None:
    if name == "custom" and not os.path.isfile(custom_file()):
        raise ValueError("no custom logo yet: mbwl-logo add FILE.svg")
    if name not in LABELS:
        raise ValueError(f"unknown style {name}: use {', '.join(LABELS)}")
    if name == "musbox" and not os.path.isfile(logo_file()):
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
        use("musbox")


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
