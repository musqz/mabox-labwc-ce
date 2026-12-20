"""Color profiles: named sets of the six desktop color roles, one tool may use each.

A profile is ~/.config/mabox-labwc-ce/profiles/NAME.profile (key=value); [colorize] of mbwl.conf says
which profile a tool uses, "follow" (default) meaning the desktop colors of colors.conf.
"""
import os
import re
from importlib import machinery, util

import mbwl_conf

ROLES = ("bg", "bg_alt", "fg", "accent", "accent_fg", "border")
ROLE_LABELS = (("bg", "Background"), ("bg_alt", "Background alt"), ("fg", "Text"), ("accent", "Accent"), ("accent_fg", "Text on accent"), ("border", "Border"))
TOOLS = ("menu", "bar", "cava", "conky", "pyradio")
HEX = re.compile(r"#[0-9a-f]{6}")
NAME = re.compile(r"[\w. -]{1,40}")
FALLBACK = {"bg": "#1a1b26", "bg_alt": "#24283b", "fg": "#c0caf5", "accent": "#7aa2f7", "accent_fg": "#1a1b26", "border": "#3b4261"}


class ProfileError(Exception):
    pass


def profile_dir() -> str:
    return os.path.join(mbwl_conf.cfg_dir(), "profiles")


def _path(name: str) -> str:
    if not NAME.fullmatch(name) or name.strip() != name or name == "follow":
        raise ProfileError("a profile name has letters, digits, space, dot, dash or underscore (max 40) and is not 'follow'")
    return os.path.join(profile_dir(), name + ".profile")


def validate(name: str) -> None:
    _path(name)


def _read(path: str) -> dict[str, str]:
    out = {}
    try:
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                k, sep, v = line.strip().partition("=")
                if sep and k in ROLES and HEX.fullmatch(v.lower()):
                    out[k] = v.lower()
    except (OSError, UnicodeDecodeError):
        pass
    return out


def desktop() -> dict[str, str]:
    """The colors of the desktop (colors.conf)."""
    return {**FALLBACK, **_read(os.path.join(mbwl_conf.cfg_dir(), "colors.conf"))}


def names() -> list[str]:
    try:
        found = (f[:-8] for f in os.listdir(profile_dir()) if f.endswith(".profile"))
        return sorted((n for n in found if NAME.fullmatch(n) and n.strip() == n and n != "follow"), key=str.lower)
    except OSError:
        return []


def load(name: str) -> dict[str, str]:
    colors = _read(_path(name))
    if len(colors) != len(ROLES):
        raise ProfileError(f"no profile named {name}")
    return colors


def save(name: str, colors: dict[str, str]) -> None:
    path = _path(name)
    colors = {k: colors[k].lower() for k in ROLES if HEX.fullmatch(colors.get(k, "").lower())}
    if len(colors) != len(ROLES):
        raise ProfileError("a profile needs all of: " + ", ".join(ROLES))
    os.makedirs(profile_dir(), exist_ok=True)
    tmp = f"{path}.{os.getpid()}.tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write("".join(f"{k}={v}\n" for k, v in colors.items()))
    os.replace(tmp, path)


def assigned(tool: str) -> str:
    return mbwl_conf.get("colorize", tool, "follow")


def colors_for(tool: str) -> dict[str, str]:
    """The colors a tool uses: its profile, or the desktop colors when it follows or the profile is gone."""
    name = assigned(tool)
    if name != "follow":
        try:
            return load(name)
        except ProfileError:
            pass
    return desktop()


# how colors are made from a wallpaper: saturation range of the background and the text, saturation and lightness range of the accent
STYLES = {
    "calm": {"bg_s": (0, 0.5), "fg_s": (0, 0.3), "acc_s": (0.45, 0.85), "acc_l": (0.5, 0.65), "label": "Calm"},
    "vibrant": {"bg_s": (0.25, 0.7), "fg_s": (0, 0.3), "acc_s": (0.75, 1.0), "acc_l": (0.5, 0.62), "label": "Vibrant"},
    "muted": {"bg_s": (0, 0.2), "fg_s": (0, 0.15), "acc_s": (0.03, 0.15), "acc_l": (0.5, 0.65), "label": "Muted"},
    "monochrome": {"bg_s": (0.12, 0.3), "fg_s": (0.08, 0.2), "acc_s": (0.3, 0.6), "acc_l": (0.65, 0.78), "label": "Monochrome", "mono": True},
    "contrast": {"bg_s": (0, 0.5), "fg_s": (0, 0.3), "acc_s": (0.55, 0.9), "acc_l": (0.5, 0.65), "label": "Contrast", "other_hue": True},
}


def current_style() -> str:
    style = mbwl_conf.get("colors", "style", "calm")
    return style if style in STYLES else "calm"


def use(tool: str, name: str) -> None:
    if tool not in TOOLS:
        raise ProfileError("tool must be one of: " + ", ".join(TOOLS))
    if name != "follow":
        load(name)
    values = dict(mbwl_conf.section("colorize"))
    values[tool] = name
    mbwl_conf.save("colorize", values)


def use_all(name: str) -> None:
    if name != "follow":
        load(name)
    mbwl_conf.save("colorize", {t: name for t in TOOLS})


def rename(old: str, new: str) -> None:
    load(old)
    if os.path.exists(_path(new)):
        raise ProfileError(f"{new} exists")
    os.rename(_path(old), _path(new))
    values = {k: (new if v == old else v) for k, v in mbwl_conf.section("colorize").items()}
    mbwl_conf.save("colorize", values)


def delete(name: str) -> None:
    load(name)
    os.remove(_path(name))
    values = {k: v for k, v in mbwl_conf.section("colorize").items() if v != name}  # those tools follow again
    mbwl_conf.save("colorize", values)


def set_role(name: str, role: str, color: str) -> None:
    if role not in ROLES or not HEX.fullmatch(color.lower()):
        raise ProfileError("use ROLE=#rrggbb with a role from: " + ", ".join(ROLES))
    save(name, {**load(name), role: color})


def colors_script():
    """mbwl-colors has no .py name, so load it by path."""
    path = os.path.join(os.path.dirname(os.path.realpath(__file__)), "mbwl-colors")
    spec = util.spec_from_loader("mbwl_colors", machinery.SourceFileLoader("mbwl_colors", path))
    mod = util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def from_palette(pal: str) -> dict[str, str]:
    mod = colors_script()
    return mod.derive(mod.pal_colors(mod.find_pal(pal)), False)


def from_wall(img: str = "") -> dict[str, str]:
    mod = colors_script()
    img = os.path.expanduser(img) if img else mod.saved_wall()
    if not os.path.isfile(img):
        raise ProfileError(f"no such file: {img}")
    return mod.derive(mod.wall_colors(img), True, mod.current_style())
