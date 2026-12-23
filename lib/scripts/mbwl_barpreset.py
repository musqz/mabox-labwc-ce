"""Bar presets: named sets of the [bar] keys of mbwl.conf.

A preset is ~/.config/musbox/bar-presets/NAME.conf (key=value), with an optional NAME.launchers.csv
and a preview NAME.png. Built-in presets ship in the config dir of the package and are read from there;
they cannot be renamed, deleted or overwritten.
"""
import colorsys
import hashlib
import os
import re
import shutil
import subprocess

import mbwl_conf
import mbwl_profile

NAME = re.compile(r"\w[\w. -]{0,39}")
SKIP = ("output", "tray_hidden")  # monitor and app specific
# the keys that make a look: a preset without them means these values, not whatever the last preset left
LOOK = {"text": "plain", "font": "", "dividers": "false", "islands": "false", "border_color": "theme", "block_colors": "theme"}
SHIPPED = ["/usr/share/musbox/bar-presets", os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "..", "configs", "bar-presets")]


class PresetError(Exception):
    pass


def user_dir() -> str:
    return os.path.join(mbwl_conf.cfg_dir(), "bar-presets")


def shipped_dir() -> str:
    return next((d for d in SHIPPED if os.path.isdir(d)), SHIPPED[0])


def check_name(name: str) -> str:
    if not NAME.fullmatch(name) or name.strip() != name:
        raise PresetError("a preset name has letters, digits, space, dot, dash or underscore (max 40)")
    return name


def _file(name: str, ext: str = ".conf") -> str:
    """The user's file when there is one, else the shipped file."""
    check_name(name)
    mine = os.path.join(user_dir(), name + ext)
    return mine if os.path.exists(mine) else os.path.join(shipped_dir(), name + ext)


def _names(d: str) -> set[str]:
    try:
        return {f[:-5] for f in os.listdir(d) if f.endswith(".conf") and NAME.fullmatch(f[:-5]) and f[:-5].strip() == f[:-5]}
    except OSError:
        return set()


def names() -> list[str]:
    return sorted(_names(user_dir()) | _names(shipped_dir()), key=str.lower)


def builtin(name: str) -> bool:
    """True while no saved preset hides the shipped one."""
    return name in _names(shipped_dir()) and name not in _names(user_dir())


def read(name: str) -> dict[str, str]:
    out = {}
    try:
        with open(_file(name), encoding="utf-8") as fh:
            for line in fh:
                k, sep, v = line.rstrip("\n").partition("=")
                if sep and k.strip() and not k.startswith("#"):
                    out[k.strip()] = v.strip()
    except (OSError, UnicodeDecodeError):
        raise PresetError(f"no preset named {name}") from None
    if not out:
        raise PresetError(f"no preset named {name}")
    return out


def save(name: str, cfg: dict[str, str], launchers: str = "") -> None:
    check_name(name)
    os.makedirs(user_dir(), exist_ok=True)
    path = os.path.join(user_dir(), name + ".conf")
    tmp = f"{path}.{os.getpid()}.tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write("".join(f"{k}={v}\n" for k, v in cfg.items() if k not in SKIP))
    os.replace(tmp, path)
    mine = os.path.join(user_dir(), name + ".launchers.csv")
    if launchers and os.path.isfile(launchers):
        shutil.copyfile(launchers, mine)
    elif os.path.exists(mine):
        os.remove(mine)


def launchers(name: str) -> str:
    """Path of the launcher list saved with the preset, or empty."""
    p = _file(name, ".launchers.csv")
    return p if os.path.isfile(p) else ""


def png(name: str) -> str:
    return os.path.join(user_dir(), check_name(name) + ".png")


def rename(old: str, new: str) -> None:
    check_name(new)
    if builtin(old):
        raise PresetError(f"{old} is built in; save a copy under another name")
    read(old)
    if new in names():
        raise PresetError(f"{new} exists")
    for ext in (".conf", ".launchers.csv", ".png"):
        if os.path.exists(os.path.join(user_dir(), old + ext)):
            os.rename(os.path.join(user_dir(), old + ext), os.path.join(user_dir(), new + ext))


def delete(name: str) -> None:
    if builtin(name):
        raise PresetError(f"{name} is built in and cannot be deleted")
    read(name)
    for ext in (".conf", ".launchers.csv", ".png"):
        if os.path.exists(os.path.join(user_dir(), name + ext)):
            os.remove(os.path.join(user_dir(), name + ext))


def active(cfg: dict[str, str]) -> str:
    """The preset whose keys all equal the current settings (the first when several do), or empty."""
    for n in names():
        try:
            p = {**LOOK, **read(n)}
        except PresetError:
            continue
        if all(cfg.get(k) == v for k, v in p.items() if k not in SKIP):
            return n
    return ""


def _hex(rgb: tuple[float, float, float]) -> str:
    return "#%02x%02x%02x" % tuple(round(max(0.0, min(1.0, v)) * 255) for v in rgb)


def _rgb(color: str) -> tuple[float, float, float]:
    return tuple(int(color[i:i + 2], 16) / 255 for i in (1, 3, 5))  # type: ignore[return-value]


def _mix(a: str, b: tuple[float, float, float], t: float) -> str:
    return _hex(tuple(x * (1 - t) + y * t for x, y in zip(_rgb(a), b)))  # type: ignore[arg-type]


def _png_size(path: str) -> tuple[int, int]:
    try:
        with open(path, "rb") as fh:
            head = fh.read(24)
        return int.from_bytes(head[16:20], "big"), int.from_bytes(head[20:24], "big")
    except OSError:
        return 0, 0


def cards_dir() -> str:
    return os.path.join(os.environ.get("XDG_CACHE_HOME", os.path.expanduser("~/.cache")), "musbox", "bar-preset-cards")


def card(name: str, active: bool, idx: int) -> tuple[str, int]:
    """The preview on a card: a title bar with the name over a body tinted per preset (the hue steps with idx); the active one in the accent color.

    Returns the image and its width; the preview itself when it cannot be made. Cards are cached by what they show.
    """
    thumb = png(name)
    w, h = _png_size(thumb)
    if not w or not h or not shutil.which("magick"):
        return thumb, w
    c = mbwl_profile.desktop()
    hue = (colorsys.rgb_to_hls(*_rgb(c["accent"]))[0] + idx * 0.17) % 1
    tone = colorsys.hls_to_rgb(hue, 0.45, 0.6)
    body, strip, edge = _mix(c["bg_alt"], tone, 0.22), _mix(c["bg"], tone, 0.55), _mix(c["bg_alt"], tone, 0.7)
    text = c["fg"]
    if active:
        strip, edge, text = c["accent"], c["accent"], c["accent_fg"]
    tw = max(w, min(560, w * 2))  # a small preview is enlarged to fill the card
    ph, bar_h, pad = round(h * tw / w), 28, 8
    cw, ch = tw + 2 * pad, round(h * tw / w) + 28 + 2 * pad
    key = hashlib.sha1(f"{name}|{active}|{body}|{strip}|{edge}|{text}|{tw}|{os.path.getmtime(thumb)}".encode()).hexdigest()
    out = os.path.join(cards_dir(), key + ".png")
    if not os.path.isfile(out):
        os.makedirs(cards_dir(), exist_ok=True)
        tmp = f"{out}.{os.getpid()}.tmp.png"
        bw = 3 if active else 1
        cmd = ["magick", "-size", f"{cw}x{ch}", f"xc:{body}", "(", thumb, "-filter", "Lanczos", "-resize", f"{tw}x{ph}!", ")",
               "-geometry", f"+{pad}+{bar_h + pad}", "-composite", "-fill", strip, "-draw", f"rectangle 0,0 {cw},{bar_h}",
               "-fill", text, "-font", "Noto-Sans-Bold", "-pointsize", "15", "-gravity", "northwest", "-annotate", f"+{pad + 2}+5", ("\u25cf " if active else "") + name,
               "-gravity", "northwest", "-fill", "none", "-stroke", edge, "-strokewidth", str(bw), "-draw", f"rectangle {bw // 2},{bw // 2} {cw - 1 - bw // 2},{ch - 1 - bw // 2}", tmp]
        if subprocess.run(cmd, capture_output=True, check=False).returncode != 0:
            return thumb, w
        try:
            os.replace(tmp, out)
        except OSError:
            return thumb, w  # another run pruned it
    return out, cw


def prune_cards(keep: set[str]) -> None:
    try:
        for f in os.listdir(cards_dir()):
            if os.path.join(cards_dir(), f) not in keep and not f.endswith(".tmp.png"):
                os.remove(os.path.join(cards_dir(), f))
    except OSError:
        pass
