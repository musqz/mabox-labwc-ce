"""Cava settings: edit ~/.config/cava/config, follow the desktop colors, give the menu headers the bar colors."""
import configparser
import json
import os
import pathlib
import re
import shutil
import subprocess
import time

import mbwl_conf

HOME = os.path.expanduser("~")
CAVA_CFG = os.path.join(os.environ.get("XDG_CONFIG_HOME", HOME + "/.config"), "cava", "config")
THEMES = os.path.join(os.path.dirname(CAVA_CFG), "themes")
FOLLOW = "mbwl"  # name of the theme written from colors.conf
LAYER_FILE = os.path.join(os.environ.get("XDG_STATE_HOME", HOME + "/.local/state"), "mabox-labwc-ce", "cava-layer")
DEFAULT_CFG = "/usr/share/mabox/common/cava/config"
SECTION = {"bar_width": "general", "bar_spacing": "general", "framerate": "general", "noise_reduction": "smoothing",
           "reverse": "output", "waveform": "output", "orientation": "output", "method": "output", "fragment_shader": "output",
           "monstercat": "smoothing", "waves": "smoothing"}
MAX_COLORS = 8
HEX = re.compile(r"#[0-9a-fA-F]{6}")
SHADERS = os.path.join(os.path.dirname(CAVA_CFG), "shaders")
RC_BEGIN, RC_END = "<!-- mbwl-cava begin -->", "<!-- mbwl-cava end -->"
RANGES = {"bar_width": (1, 20), "bar_spacing": (0, 10), "framerate": (30, 240), "noise_reduction": (0, 100),
          "reverse": (0, 1), "height": (50, 1000), "width": (20, 100), "follow_flip": (0, 1)}
DEFAULTS = {"height": "200", "width": "60", "follow_style": "duo", "follow_flip": "0", "position": "bottom", "align": "center", "output": ""}
STYLES = ("mono", "duo", "full")
LAYERS = ("normal", "top", "below")
STYLE_KEYS = {"bars": (0, 0, 0), "waves": (0, 1, 1), "waveform": (1, 0, 0)}  # waveform, monstercat, waves
ORIENTATIONS = ("bottom", "top", "horizontal")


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


def set_key(key: str, value: str, active: bool = True, path: str = "") -> None:
    """Write key = value into the cava config: the first line of the key (commented or not) is replaced, duplicates go."""
    path = path or CAVA_CFG
    try:
        lines = pathlib.Path(path).read_text(encoding="utf-8").splitlines()
    except OSError:
        lines = []
    new = ("" if active else "; ") + f"{key} = {value}"
    pat = re.compile(r"^\s*;?\s*" + re.escape(key) + r"\s*=")
    want = SECTION.get(key)  # method exists in [input] and [output]
    out, done, here = [], False, ""
    for line in lines:
        head = re.match(r"\s*\[(\w+)\]", line)
        here = head.group(1) if head else here
        if pat.match(line) and want in (None, here):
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
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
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
        v = pathlib.Path(LAYER_FILE).read_text(encoding="utf-8").strip()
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
    elif key == "style" and val not in STYLE_KEYS:
        raise ValueError("style must be bars, waves or waveform")
    elif key == "orientation" and val not in ORIENTATIONS:
        raise ValueError("orientation must be bottom, top or horizontal")
    elif key == "position" and val not in ("bottom", "top"):
        raise ValueError("position must be bottom or top")
    elif key == "align" and val not in ("left", "center", "right"):
        raise ValueError("align must be left, center or right")
    elif key == "output" and not re.fullmatch(r"[A-Za-z0-9 _.:+-]{0,60}", val):
        raise ValueError("output must be an output name such as DP-1, or empty for the first one")
    elif key not in ("layer", "follow_style", "style", "orientation", "position", "align", "output"):
        raise ValueError("unknown setting: %s" % key)
    return val


def set_value(key: str, val: str) -> None:
    check(key, val)
    if key in ("bar_width", "bar_spacing", "framerate", "noise_reduction", "reverse"):
        set_key(key, val)
        reload()
    elif key == "style":
        for k, v in zip(("waveform", "monstercat", "waves"), STYLE_KEYS[val]):
            set_key(k, str(v))
        reload()
    elif key == "orientation":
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
    out["gradient"] = cfg.get("gradient", "0")
    out["style"] = "waveform" if cfg.get("waveform") == "1" else "waves" if cfg.get("waves") == "1" else "bars"
    out["orientation"] = cfg.get("orientation", "bottom")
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


def manual() -> list[str]:
    """The gradient colors of the config itself, whether or not a theme is in use."""
    cfg = read()
    n = int(cfg["gradient_count"]) if cfg.get("gradient_count", "").isdigit() else 3
    found = [cfg.get("gradient_color_%d" % i, "") for i in range(1, min(n, MAX_COLORS) + 1)]
    found = [c.lower() for c in found if HEX.fullmatch(c)]
    return found if len(found) >= 2 else ["#59cc33", "#e4a667"]


def write_gradient(cols: list[str]) -> None:
    """Own gradient of 2 to 8 colors; cava reads every active gradient_color line, so the unused ones are commented out."""
    if not 2 <= len(cols) <= MAX_COLORS or not all(HEX.fullmatch(c) for c in cols):
        raise ValueError("a gradient needs 2 to %d colors like #rrggbb" % MAX_COLORS)
    if read().get("theme") not in (None, "none"):
        set_key("theme", "'none'", active=False)
    set_key("gradient", "1")
    set_key("gradient_count", str(len(cols)))
    for i in range(1, MAX_COLORS + 1):
        set_key("gradient_color_%d" % i, "'%s'" % (cols[i - 1].lower() if i <= len(cols) else "#000000"), active=i <= len(cols))
    reload()


def set_solid(color: str) -> None:
    if not HEX.fullmatch(color):
        raise ValueError("a color looks like #rrggbb")
    if read().get("theme") not in (None, "none"):
        set_key("theme", "'none'", active=False)
    set_key("foreground", "'%s'" % color.lower())
    set_key("gradient", "0")
    reload()


def use_gradient() -> None:
    write_gradient(manual())


def choose(kind: str, start: str = "#59cc33") -> str:
    """A color from the dialog (pick) or a click on the screen; empty when cancelled."""
    cmd = ["mb-colorpick"] if kind == "screen" else ["yad", "--color", "--init-color=" + start]
    try:
        out = subprocess.run(cmd, capture_output=True, text=True).stdout
    except OSError as exc:
        raise ValueError("%s is not installed" % cmd[0]) from exc
    m = HEX.search(out)
    return m.group(0).lower() if m else ""


def edit_color(arg: str, value: str) -> None:
    cols = manual()
    if arg == "add":
        if len(cols) >= MAX_COLORS:
            raise ValueError("at most %d colors" % MAX_COLORS)
        cols.append(cols[-1])
    elif arg == "reverse":
        cols.reverse()
    elif arg.isdigit() and 1 <= int(arg) <= len(cols):
        i = int(arg) - 1
        if value == "remove":
            if len(cols) <= 2:
                raise ValueError("a gradient needs at least 2 colors")
            del cols[i]
        else:
            new = value if HEX.fullmatch(value) else choose(value, cols[i])
            if not new:
                return
            cols[i] = new
    else:
        raise ValueError("color needs a number from 1 to %d, add or reverse" % len(cols))
    write_gradient(cols)


def pick_solid(value: str) -> None:
    color = value if HEX.fullmatch(value) else choose(value, read().get("foreground", "#59cc33"))
    if color:
        set_solid(color)


def shaders() -> list[str]:
    try:
        return sorted(n for n in os.listdir(SHADERS) if n.endswith(".frag"))
    except OSError:
        return []


def start_shader(name: str) -> None:
    """Shaders need cava's own OpenGL window, not the terminal: run cava with a copy of the config that selects the shader."""
    if name not in shaders():
        raise ValueError("no shader named %s" % name)
    path = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "mbwl-cava-shader.conf")
    shutil.copy2(CAVA_CFG, path)
    set_key("method", "sdl_glsl", path=path)
    set_key("fragment_shader", name, path=path)
    subprocess.Popen(["setsid", "-f", "cava", "-p", path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def outputs() -> list[dict]:
    try:
        data = json.loads(subprocess.run(["wlr-randr", "--json"], capture_output=True, text=True).stdout)
    except (OSError, ValueError):
        return []
    return [o for o in data if o.get("enabled")]


def pick_output(all_outputs: list[dict], match: str) -> dict | None:
    """The output whose name is match, or whose make and model contain it; the first one otherwise."""
    for o in all_outputs:
        if match and (o.get("name") == match or match.lower() in ("%s %s" % (o.get("make", ""), o.get("model", ""))).lower()):
            return o
    return all_outputs[0] if all_outputs else None


def geometry(all_outputs: list[dict] | None = None) -> dict | None:
    """Window size and top-left corner in layout pixels, from the settings and the chosen output."""
    outs = outputs() if all_outputs is None else all_outputs
    mine = {**DEFAULTS, **mbwl_conf.section("cava")}
    o = pick_output(outs, os.environ.get("MB_CAVA_OUTPUT") or mine["output"])
    if not o:
        return None
    mode = next((m for m in o.get("modes", []) if m.get("current")), None)
    if not mode:
        return None
    w, h = (mode["height"], mode["width"]) if re.search("90|270", str(o.get("transform", ""))) else (mode["width"], mode["height"])
    scale = o.get("scale") or 1
    ow, oh = int(w / scale), int(h / scale)
    pct = int(mine["width"]) if mine["width"].isdigit() else 60
    height = int(os.environ.get("MB_CAVA_HEIGHT") or (mine["height"] if mine["height"].isdigit() else 200))
    width = ow * pct // 100
    ox, oy = o.get("position", {}).get("x", 0), o.get("position", {}).get("y", 0)
    x = ox + {"left": 0, "right": ow - width}.get(mine["align"], (ow - width) // 2)
    return {"width": width, "height": height, "x": x, "y": oy, "edge": "up" if mine["position"] == "top" else "down"}


def rc_rules(g: dict) -> str:
    return f"""{RC_BEGIN}
    <windowRule identifier="cava-transparent">
      <action name="SetDecorations" decorations="none"/>
      <action name="MoveTo" x="{g['x']}" y="{g['y']}"/>
      <action name="MoveToEdge" direction="{g['edge']}" snapWindows="no"/>
    </windowRule>
    <windowRule title="cavatransparent-top">
      <action name="ToggleAlwaysOnTop"/>
    </windowRule>
    <windowRule title="cavatransparent-below">
      <action name="ToggleAlwaysOnBottom"/>
    </windowRule>
    {RC_END}"""


def apply_rules(g: dict, rc: str = "") -> bool:
    """Put the window rules for the chosen position into rc.xml; true when the file changed."""
    rc = rc or os.path.join(mbwl_conf.cfg_dir(), "rc.xml")
    try:
        text = pathlib.Path(rc).read_text(encoding="utf-8")
    except OSError:
        return False
    block = rc_rules(g)
    if RC_BEGIN in text and RC_END in text:
        a, b = text.index(RC_BEGIN), text.index(RC_END) + len(RC_END)
        new = text[:a] + block + text[b:]
    else:
        for pat in (r'[ \t]*<windowRule identifier="cava-transparent">.*?</windowRule>\n', r'[ \t]*<windowRule title="cavatransparent-(?:top|below)">.*?</windowRule>\n'):
            text = re.sub(pat, "", text, flags=re.S)
        masked = re.sub(r"<!--.*?-->", lambda m: " " * len(m.group(0)), text, flags=re.S)
        end = masked.rfind("</windowRules>")
        if end < 0:
            return False
        new = text[:end] + "  " + block + "\n  " + text[end:]
    if new == text:
        return False
    tmp = rc + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(new)
    os.replace(tmp, rc)
    return True


def window() -> tuple[int, int] | None:
    """Make rc.xml place the window as set (labwc reloads when that changed); return its width and height."""
    g = geometry()
    if not g:
        return None
    if apply_rules(g) and os.environ.get("WAYLAND_DISPLAY"):
        subprocess.run(["labwc", "-r"], check=False)
        time.sleep(0.5)
    return g["width"], g["height"]
