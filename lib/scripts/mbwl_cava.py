"""Cava settings: edit ~/.config/cava/config, follow the desktop colors, give the menu headers the bar colors."""
import configparser
import json
import os
import pathlib
import re
import shutil
import struct
import subprocess
import time
import zlib

import mbwl_conf
import mbwl_profile

HOME = os.path.expanduser("~")
CAVA_CFG = os.path.join(os.environ.get("XDG_CONFIG_HOME", HOME + "/.config"), "cava", "config")
THEMES = os.path.join(os.path.dirname(CAVA_CFG), "themes")
FOLLOW = "mbwl"  # name of the theme written from colors.conf
LAYER_FILE = os.path.join(os.environ.get("XDG_STATE_HOME", HOME + "/.local/state"), "musbox", "cava-layer")
DEFAULT_CFG = "/usr/share/mabox/common/cava/config"
SECTION = {"bar_width": "general", "bar_spacing": "general", "framerate": "general", "noise_reduction": "smoothing",
           "reverse": "output", "waveform": "output", "orientation": "output", "method": "output", "fragment_shader": "output",
           "monstercat": "smoothing", "waves": "smoothing"}
MAX_COLORS = 8
HEX = re.compile(r"#[0-9a-fA-F]{6}")
SHADERS = os.path.join(os.path.dirname(CAVA_CFG), "shaders")
RANGES = {"bar_width": (1, 20), "bar_spacing": (0, 10), "framerate": (30, 240), "noise_reduction": (0, 100),
          "reverse": (0, 1), "height": (50, 1000), "width": (20, 100), "follow_flip": (0, 1)}
DEFAULTS = {"height": "200", "width": "60", "follow_style": "duo", "follow_flip": "0"}
STYLES = ("mono", "duo")
LAYERS = ("normal", "top", "below")
STYLE_KEYS = {"bars": (0, 0, 0), "waves": (0, 1, 1)}  # waveform, monstercat, waves; waveform flickers in a terminal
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
    return mbwl_profile.colors_for("cava")


def follow_stops(style: str = "", flip: str = "") -> list[str]:
    """Desktop colors for the bars, bottom to top: mono = the accent, duo = accent and text."""
    c = colors()
    cfg = mbwl_conf.section("cava")
    style = style or cfg.get("follow_style", DEFAULTS["follow_style"])
    accent, fg = c.get("accent", "#f5c400"), c.get("fg", "#cdcbcb")
    flip = (flip or cfg.get("follow_flip")) == "1"
    if style == "mono":
        return [fg, fg] if flip else [accent, accent]
    stops = [accent, fg]
    return stops[::-1] if flip else stops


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
    try:  # names go into menu lines and shell commands, so only plain ones
        return sorted(n for n in os.listdir(THEMES) if n != FOLLOW and re.fullmatch(r"[\w.-]+", n) and os.path.isfile(os.path.join(THEMES, n)))
    except OSError:
        return []


def theme_colors(name: str) -> list[str]:
    try:
        text = pathlib.Path(THEMES, name).read_text(encoding="utf-8")
    except OSError:
        return []
    return re.findall(r"^\s*(?:\w+_)?color_\d+\s*=\s*['\"]?(#[0-9A-Fa-f]{6})", text, re.M)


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
    path = os.path.join(THEMES, name)
    text = pathlib.Path(path).read_text(encoding="utf-8")
    if re.search(r"^\s*background\s*=", text, re.M):  # a theme background makes the transparent window opaque
        pathlib.Path(path).write_text(re.sub(r"^\s*background\s*=.*\n?", "", text, flags=re.M), encoding="utf-8")
    set_key("theme", "'%s'" % name)
    reload()


def new_theme(name: str) -> str:
    """A theme file with the colors the bars have now; an existing one is never overwritten. Returns its path."""
    if not re.fullmatch(r"\w[\w.-]*", name) or name == FOLLOW:
        raise ValueError("a theme name has letters, digits, _ . and -")
    cols = stops() or follow_stops()
    cols = (cols * 2)[:max(len(cols), 2)][:MAX_COLORS]
    body = "[color]\ngradient = 1\n"  # no gradient_count: a color line added by hand counts at once
    body += "".join("gradient_color_%d = '%s'\n" % (i, c) for i, c in enumerate(cols, 1))
    os.makedirs(THEMES, exist_ok=True)
    path = os.path.join(THEMES, name)
    try:
        with open(path, "x", encoding="utf-8") as fh:
            fh.write(body)
    except FileExistsError:
        raise ValueError("there already is a theme named %s" % name)
    return path


def delete_theme(name: str) -> None:
    if name not in themes():
        raise ValueError("no cava theme named %s" % name)
    os.remove(os.path.join(THEMES, name))
    _set_flipped(_flipped() - {name})
    if read().get("theme") == name:
        set_key("theme", "'none'", active=False)
        reload()


def watch_theme(name: str, seconds: float = 4 * 3600, poll: float = 1) -> None:
    """Reload cava each time the theme in use is saved; the editor does not tell cava."""
    path = os.path.join(THEMES, name)

    def saved() -> int:
        try:
            return os.stat(path).st_mtime_ns
        except OSError:
            return 0

    last, end = saved(), time.monotonic() + seconds
    while time.monotonic() < end:
        time.sleep(poll)
        now = saved()
        if now and now != last:
            last = now
            if read().get("theme") == name:
                reload()


def _flipped() -> set[str]:
    """The themes (and "own", the own gradient) whose colors are reversed now."""
    return set(filter(None, mbwl_conf.section("cava").get("flipped", "").split()))


def _set_flipped(names: set[str]) -> None:
    cfg = mbwl_conf.section("cava")
    cfg["flipped"] = " ".join(sorted(names))
    mbwl_conf.save("cava", cfg)


def _color_source() -> str:
    theme = read().get("theme")
    return theme if theme in themes() else "own"


def flipped() -> bool:
    if following():
        return mbwl_conf.section("cava").get("follow_flip") == "1"
    return _color_source() in _flipped()


def _reverse_theme(name: str) -> bool:
    path = pathlib.Path(THEMES, name)
    text = old = path.read_text(encoding="utf-8")
    for prefix in ("gradient_color_", "horizontal_gradient_color_"):
        line = re.compile(r"^([ \t]*%s(\d+)\s*=\s*)(.*)$" % prefix, re.M)
        now = {int(m.group(2)): m.group(3) for m in line.finditer(text)}  # the last line of a number counts
        new = dict(zip(sorted(now), [now[n] for n in sorted(now, reverse=True)]))
        text = line.sub(lambda m: m.group(1) + new[int(m.group(2))], text)
    path.write_text(text, encoding="utf-8")
    return text != old


def flip() -> None:
    """Reverse the colors in use: desktop colors, a theme or the own gradient."""
    if following():
        set_value("follow_flip", "0" if flipped() else "1")
        return
    source = _color_source()
    if source != "own":
        if not _reverse_theme(source):
            return
        reload()
    elif read().get("gradient") == "1":
        write_gradient(manual()[::-1])
    else:
        return  # one solid color
    _set_flipped(_flipped() ^ {source})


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
    hidden = subprocess.run(["wlrctl", "toplevel", "find", "app_id:cava-transparent", "state:minimized"], capture_output=True).returncode == 0
    subprocess.run(["wlrctl", "toplevel", "close", "app_id:cava-transparent"], check=False)
    for _ in range(30):
        if not running():
            break
        subprocess.run(["sleep", "0.1"])
    if hidden:  # a hidden window stays hidden; it opens with the new settings next time
        return
    subprocess.Popen(["setsid", "-f", "mbwl-cava"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def check(key: str, val: str) -> str:
    if key in RANGES:
        lo, hi = RANGES[key]
        if not (val.isdigit() and lo <= int(val) <= hi):
            raise ValueError("%s must be a whole number from %d to %d" % (key, lo, hi))
    elif key == "follow_style" and val not in STYLES:
        raise ValueError("follow_style must be mono or duo")
    elif key == "layer" and val not in LAYERS:
        raise ValueError("layer must be normal, top or below")
    elif key == "style" and val not in STYLE_KEYS:
        raise ValueError("style must be bars or waves")
    elif key == "orientation" and val not in ORIENTATIONS:
        raise ValueError("orientation must be bottom, top or horizontal")
    elif key not in ("layer", "follow_style", "style", "orientation"):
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
            set_follow(True)  # the style only shows when cava follows the desktop colors
        else:
            restart_window()


def status() -> dict[str, str]:
    cfg, mine = read(), mbwl_conf.section("cava")
    out = {k: cfg.get(k, "") for k in ("bar_width", "bar_spacing", "framerate", "noise_reduction", "reverse", "theme")}
    out["follow"] = "true" if cfg.get("theme") == FOLLOW else "false"
    out["gradient"] = "0" if cfg.get("theme") not in (None, "", "none") else cfg.get("gradient", "0")  # a theme brings its own colors
    out["style"] = "waveform" if cfg.get("waveform") == "1" else "waves" if cfg.get("waves") == "1" else "bars"
    out["orientation"] = cfg.get("orientation", "bottom")
    out["layer"] = layer()
    out["flip"] = "true" if flipped() else "false"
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
    n = int(cfg["gradient_count"]) if cfg.get("gradient_count", "").isdigit() else MAX_COLORS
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
    try:
        if kind == "screen":
            spot = subprocess.run(["slurp", "-p", "-b", "00000000", "-f", "%x %y"], capture_output=True, text=True).stdout.split()
            if len(spot) != 2:
                return ""
            px = subprocess.run(["grim", "-g", "%s,%s 1x1" % tuple(spot), "-t", "ppm", "-"], capture_output=True).stdout[-3:]
            return "#%02x%02x%02x" % tuple(px) if len(px) == 3 else ""
        if kind != "pick":
            raise ValueError("use a color like #rrggbb, pick or screen")
        out = subprocess.run(["yad", "--color", "--init-color=" + start], capture_output=True, text=True).stdout
    except OSError as exc:
        raise ValueError("%s is not installed" % exc.filename) from exc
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
    # the mark of "Reverse colors" says nothing about edited colors
    _set_flipped(_flipped() ^ {"own"} if arg == "reverse" else _flipped() - {"own"})


def pick_solid(value: str) -> None:
    color = value if HEX.fullmatch(value) else choose(value, read().get("foreground", "#59cc33"))
    if color:
        set_solid(color)


def shaders() -> list[str]:
    try:
        return sorted(n for n in os.listdir(SHADERS) if n.endswith(".frag") and re.fullmatch(r"[\w.-]+", n))
    except OSError:
        return []


def start_shader(name: str) -> None:
    """Shaders need cava's own OpenGL window, not the terminal: run cava with a copy of the config that selects the shader."""
    if name not in shaders():
        raise ValueError("no shader named %s" % name)
    path = os.path.join(os.environ.get("XDG_RUNTIME_DIR") or os.path.dirname(SWATCHES), "mbwl-cava-shader.conf")
    subprocess.run(["pkill", "-f", "cava -p .*mbwl-cava-shader.conf"], check=False)  # one shader window at a time
    os.makedirs(os.path.dirname(path), exist_ok=True)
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


def window() -> tuple[int, int] | None:
    """Width and height of the cava window in pixels: a share of the output's width (MB_CAVA_OUTPUT picks the output)."""
    o = pick_output(outputs(), os.environ.get("MB_CAVA_OUTPUT", ""))
    mode = next((m for m in (o or {}).get("modes", []) if m.get("current")), None)
    if not mode:
        return None
    w = mode["height"] if re.search("90|270", str(o.get("transform", ""))) else mode["width"]
    mine = {**DEFAULTS, **mbwl_conf.section("cava")}
    pct = int(mine["width"]) if mine["width"].isdigit() else 60
    height = int(os.environ.get("MB_CAVA_HEIGHT") or (mine["height"] if mine["height"].isdigit() else 200))
    return int(w / (o.get("scale") or 1)) * pct // 100, height


SWATCHES = os.path.join(os.environ.get("XDG_CACHE_HOME", HOME + "/.cache"), "musbox", "cava-swatch")


def swatch(color: str) -> str:
    """A small square PNG of the color, for a menu icon."""
    path = os.path.join(SWATCHES, color.lstrip("#").lower() + ".png")
    if not os.path.isfile(path):
        size = 24
        rgb = bytes(int(color[i:i + 2], 16) for i in (1, 3, 5))
        raw = b"".join(b"\0" + rgb * size for _ in range(size))

        def chunk(kind: bytes, data: bytes) -> bytes:
            body = kind + data
            return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

        png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0)) \
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")
        os.makedirs(SWATCHES, exist_ok=True)
        with open(path + ".tmp", "wb") as fh:
            fh.write(png)
        os.replace(path + ".tmp", path)
    return path
