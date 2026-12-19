"""Cava settings: edit ~/.config/cava/config, follow the desktop colors, give the menu headers the bar colors."""
import configparser
import os
import re
import shutil
import subprocess

import mbwl_conf

HOME = os.path.expanduser("~")
CAVA_CFG = os.path.join(os.environ.get("XDG_CONFIG_HOME", HOME + "/.config"), "cava", "config")
THEMES = os.path.join(os.path.dirname(CAVA_CFG), "themes")
FOLLOW = "mbwl"  # name of the theme written from colors.conf
LAYER_FILE = os.path.join(os.environ.get("XDG_STATE_HOME", HOME + "/.local/state"), "mabox-labwc-ce", "cava-layer")
DEFAULT_CFG = "/usr/share/mabox/common/cava/config"
SECTION = {"bar_width": "general", "bar_spacing": "general", "framerate": "general", "noise_reduction": "smoothing",
           "reverse": "output", "theme": "color", "gradient": "color", "gradient_count": "color", "foreground": "color"}
RANGES = {"bar_width": (1, 20), "bar_spacing": (0, 10), "framerate": (30, 240), "noise_reduction": (0, 100),
          "reverse": (0, 1), "height": (50, 1000), "width": (20, 100), "follow_flip": (0, 1)}
DEFAULTS = {"height": "200", "width": "60", "follow_style": "duo", "follow_flip": "0"}
STYLES = ("mono", "duo", "full")
LAYERS = ("normal", "top", "below")


def _parser() -> configparser.ConfigParser:
    p = configparser.ConfigParser(delimiters=("=",), interpolation=None, strict=False, comment_prefixes=(";", "#"))
    p.optionxform = str
    return p


def read(path: str = "") -> dict[str, str]:
    """All keys of a cava config, sections flattened, quotes removed; the last duplicate wins."""
    p = _parser()
    try:
        p.read(path or CAVA_CFG, encoding="utf-8")
    except (configparser.Error, OSError, UnicodeDecodeError):
        return {}
    return {k: v.strip().strip("'\"") for s in p.sections() for k, v in p[s].items()}


def set_key(key: str, value: str, active: bool = True) -> None:
    """Write key = value into the cava config: the first line of the key (commented or not) is replaced, duplicates go."""
    try:
        lines = open(CAVA_CFG, encoding="utf-8").read().splitlines()
    except OSError:
        lines = []
    new = ("" if active else "; ") + f"{key} = {value}"
    pat = re.compile(r"^\s*;?\s*" + re.escape(key) + r"\s*=")
    out, done = [], False
    for line in lines:
        if pat.match(line):
            if not done:
                out.append(new)
                done = True
        else:
            out.append(line)
    if not done:
        head = "[%s]" % SECTION.get(key, "color")
        if head in out:
            out.insert(out.index(head) + 1, new)
        else:
            out += [head, new]
    os.makedirs(os.path.dirname(CAVA_CFG), exist_ok=True)
    with open(CAVA_CFG, "w", encoding="utf-8") as fh:
        fh.write("\n".join(out) + "\n")


def reload() -> None:
    subprocess.run(["pkill", "-x", "-USR1", "cava"], check=False)


def colors() -> dict[str, str]:
    out = {}
    try:
        for line in open(os.path.join(mbwl_conf.cfg_dir(), "colors.conf"), encoding="utf-8"):
            k, sep, v = line.strip().partition("=")
            if sep and v:
                out[k] = v
    except OSError:
        pass
    return out


def follow_stops() -> list[str]:
    """Desktop colors for the bars, bottom to top: mono = the accent, duo = accent and text, full = border, accent, text."""
    c = colors()
    cfg = mbwl_conf.section("cava")
    style = cfg.get("follow_style", DEFAULTS["follow_style"])
    accent, fg = c.get("accent", "#f5c400"), c.get("fg", "#cdcbcb")
    stops = {"mono": [accent, accent], "full": [c.get("border", accent), accent, fg]}.get(style, [accent, fg])
    return stops[::-1] if cfg.get("follow_flip") == "1" else stops


def write_theme() -> None:
    stops = follow_stops()
    body = "[color]\ngradient = 1\ngradient_count = %d\n" % len(stops)
    body += "".join("gradient_color_%d = '%s'\n" % (i, s) for i, s in enumerate(stops, 1))
    os.makedirs(THEMES, exist_ok=True)
    path = os.path.join(THEMES, FOLLOW)
    with open(path + ".tmp", "w", encoding="utf-8") as fh:
        fh.write(body)
    os.replace(path + ".tmp", path)


def following() -> bool:
    return read().get("theme") == FOLLOW


def refresh() -> None:
    """The desktop colors changed: rewrite the followed theme when cava uses it."""
    if following():
        write_theme()
        reload()


def themes() -> list[str]:
    try:
        return sorted(n for n in os.listdir(THEMES) if n != FOLLOW and os.path.isfile(os.path.join(THEMES, n)))
    except OSError:
        return []


def set_follow(on: bool) -> None:
    if on:
        write_theme()
        set_key("theme", "'%s'" % FOLLOW)
    else:
        set_key("theme", "'none'", active=False)
    reload()


def set_theme(name: str) -> None:
    if name not in themes():
        raise ValueError("no cava theme named %s" % name)
    set_key("theme", "'%s'" % name)
    reload()


def stops() -> list[str]:
    """The colors the bars have now, bottom to top; empty when the config says nothing."""
    cfg = read()
    src = cfg
    theme = cfg.get("theme")
    if theme and theme != "none":
        src = read(os.path.join(THEMES, theme)) or cfg
    for flag, prefix in (("gradient", "gradient_color_"), ("horizontal_gradient", "horizontal_gradient_color_")):
        if src.get(flag) == "1":
            n = int(src["gradient_count"]) if flag == "gradient" and src.get("gradient_count", "").isdigit() else 8
            found = [src.get(prefix + str(i)) for i in range(1, n + 1)]
            found = [c for c in found if c and re.fullmatch(r"#[0-9a-fA-F]{6}", c)]
            if found:
                return found
    one = src.get("foreground", "")
    return [one] if re.fullmatch(r"#[0-9a-fA-F]{6}", one) else []


def layer() -> str:
    try:
        v = open(LAYER_FILE, encoding="utf-8").read().strip()
    except OSError:
        return "normal"
    return v if v in LAYERS else "normal"


def running() -> bool:
    return subprocess.run(["wlrctl", "toplevel", "find", "app_id:cava-transparent"], capture_output=True).returncode == 0


def restart_window() -> None:
    """The layer and size are read when the window opens, so a running window is reopened."""
    if not running():
        return
    subprocess.run(["wlrctl", "toplevel", "close", "app_id:cava-transparent"], check=False)
    for _ in range(30):
        if not running():
            break
        subprocess.run(["sleep", "0.1"])
    subprocess.Popen(["setsid", "-f", "mbwl-cava"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def check(key: str, val: str) -> str:
    if key in RANGES:
        lo, hi = RANGES[key]
        if not (val.isdigit() and lo <= int(val) <= hi):
            raise ValueError("%s must be a whole number from %d to %d" % (key, lo, hi))
    elif key == "follow_style" and val not in STYLES:
        raise ValueError("follow_style must be mono, duo or full")
    elif key == "layer" and val not in LAYERS:
        raise ValueError("layer must be normal, top or below")
    elif key not in ("layer", "follow_style"):
        raise ValueError("unknown setting: %s" % key)
    return val


def set_value(key: str, val: str) -> None:
    check(key, val)
    if key in ("bar_width", "bar_spacing", "framerate", "noise_reduction", "reverse"):
        set_key(key, val)
        reload()
    elif key == "layer":
        os.makedirs(os.path.dirname(LAYER_FILE), exist_ok=True)
        with open(LAYER_FILE, "w", encoding="utf-8") as fh:
            fh.write(val + "\n")
        restart_window()
    else:
        cfg = mbwl_conf.section("cava")
        cfg[key] = val
        mbwl_conf.save("cava", cfg)
        if key.startswith("follow_"):
            refresh()
        else:
            restart_window()


def status() -> dict[str, str]:
    cfg, mine = read(), mbwl_conf.section("cava")
    out = {k: cfg.get(k, "") for k in ("bar_width", "bar_spacing", "framerate", "noise_reduction", "reverse", "theme")}
    out["follow"] = "true" if cfg.get("theme") == FOLLOW else "false"
    out["layer"] = layer()
    out.update({k: mine.get(k, d) for k, d in DEFAULTS.items()})
    return out


def reset() -> None:
    """Back to the Mabox default config; the old one stays as config.bak."""
    if not os.path.isfile(DEFAULT_CFG):
        raise ValueError("%s not found" % DEFAULT_CFG)
    if os.path.isfile(CAVA_CFG):
        shutil.copy2(CAVA_CFG, CAVA_CFG + ".bak")
    shutil.copy2(DEFAULT_CFG, CAVA_CFG)
    reload()
