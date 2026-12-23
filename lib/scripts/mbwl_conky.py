"""Clicks on a conky.

usage: mbwl-conky click left|right   left: the conky's menu; right: its settings menu
       mbwl-conky which           print the config of the conky under the pointer
       mbwl-conky toggle          stop the conkies, or start the ones in ~/.config/conky/conky-sessionfile (W-c)
       mbwl-conky manager         menu with every conky: click to start or stop it (W-A-c)
       mbwl-conky recolor         give the conkies that follow the wallpaper its colors again (runs after every wallpaper change)
       mbwl-conky pin             put the conkies of the session file on the monitor of `output` in [conky] of mbwl.conf (default: the bar output)

Left click: ~/.config/conky/menuscripts/NAME (executable, gets "left"), else NAME.csv as a menu (one line = run it).
NAME is the config file name without .conkyrc, up to "_mb".
Right click: edit the left click menu, position, transparency, borders, shadow, font, colors, edit or reload the config, stop.
leftclick=off or rightclick=off in [conky] of mbwl.conf turns a click off. [conky_colors] lists the conkies that follow the wallpaper (set in their Colors menu). `output` there picks the monitor for the conkies. A click on anything but a conky does nothing.
"""
import functools
import glob
import os
import re
import shlex
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import mbwl_conf  # noqa: E402
import mbwl_logo  # noqa: E402
import mbwl_profile  # noqa: E402

CONKY_DIR = os.path.join(os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config")), "conky")


def run(*cmd: str) -> str:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=5, check=False).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def config_under_pointer() -> str:
    """The -c file of the conky under the pointer, "" when the pointer is not over a conky."""
    m = re.search(r"^WINDOW=(\d+)$", run("xdotool", "getmouselocation", "--shell"), re.M)
    if not m:
        return ""
    args = re.findall(r'"([^"]*)"', run("xprop", "-id", m.group(1), "WM_COMMAND"))
    if "conky" not in os.path.basename(args[0] if args else "") or "-c" not in args[:-1]:
        return ""
    path = os.path.expanduser(args[args.index("-c") + 1])
    return path if os.path.isfile(path) else ""


def name_of(config: str) -> str:
    return os.path.basename(config).removesuffix(".conkyrc").split("_mb")[0]


def menu_lines(path: str) -> list[str]:
    try:
        with open(path, encoding="utf-8") as fh:
            return [line.rstrip("\r\n") for line in fh if line.strip() and not line.lstrip().startswith("#")]
    except OSError:
        return []


def left_click(config: str) -> None:
    name = name_of(config)
    if mbwl_conf.get("conky", "leftclick", "on") == "off":
        return
    script = os.path.join(CONKY_DIR, "menuscripts", name)
    csv = script + ".csv"
    if os.path.isfile(script) and os.access(script, os.X_OK):
        subprocess.Popen([script, "left"], start_new_session=True)
    elif (lines := menu_lines(csv)):
        if len(lines) == 1:
            cmd = lines[0].partition(",")[2]
            if cmd:
                subprocess.Popen(["sh", "-c", cmd], start_new_session=True)
        else:
            subprocess.Popen(["mbwl-menu", "--at-pointer", "--csv", csv], start_new_session=True)

ALIGNMENTS = [("top_left", "Top left"), ("top_middle", "Top"), ("top_right", "Top right"), ("middle_left", "Left"),
              ("middle_middle", "Center"), ("middle_right", "Right"), ("bottom_left", "Bottom left"),
              ("bottom_middle", "Bottom"), ("bottom_right", "Bottom right")]
GAPS = {"top_left": (30, 60), "top_right": (30, 60), "bottom_left": (30, 60), "bottom_right": (30, 60),
        "top_middle": (0, 60), "bottom_middle": (0, 60), "middle_left": (30, 0), "middle_right": (30, 0),
        "middle_middle": (0, 0)}
MENU_TEMPLATE = """# Add your commands here
# Syntax is simple: Label,command
# examples:

#The Gimp,gimp
#Firefox,firefox --new-window https://maboxlinux.org
#Btop,kitty btop

# If only one command is uncommented it will run, if more commands are available a menu will be shown
"""


def conf_get(path: str, key: str) -> str:
    """The value of a conky.config line, without the comma or quotes; "" when the key is not set."""
    try:
        with open(path, encoding="utf-8") as fh:
            m = re.search(rf"^\s*{re.escape(key)}\s*=\s*(.*?),?\s*(?:--.*)?$", fh.read(), re.M)
    except OSError:
        return ""
    return m.group(1).strip("'\"") if m else ""


def conf_set(path: str, key: str, value: str, quote: bool = False) -> None:
    """Set a key in conky.config; a key that is not there is added at the top of the section."""
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    line = f"{key} = '{value}'," if quote else f"{key} = {value},"
    pat = re.compile(rf"^(\s*){re.escape(key)}\s*=.*$", re.M)
    if pat.search(text):
        text = pat.sub(lambda m: m.group(1) + line, text, count=1)
    else:
        text = re.sub(r"^(conky\.config\s*=\s*\{)[ \t]*$", lambda m: m.group(1) + "\n\t" + line, text, count=1, flags=re.M)
    tmp = path + ".new"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(text)
    os.replace(tmp, path)


def monitor_names() -> list[str]:
    """Monitor names in the order Xwayland numbers them; that order can change from one login to the next."""
    return re.findall(r"^\s*\d+:\s+\S+\s+\S+\s+(\S+)$", run("xrandr", "--listmonitors"), re.M)


def pin_head(path: str) -> None:
    """Set xinerama_head to the monitor the conkies belong on; nothing when no output is set or it is not there."""
    want = mbwl_conf.get("conky", "output", "")
    if not want:
        want = mbwl_conf.get("bar", "output", "*")
    names = monitor_names()
    if want in names and (conf_get(path, "xinerama_head") or "0") != str(names.index(want)):
        conf_set(path, "xinerama_head", str(names.index(want)))


def pin_session() -> None:
    try:
        with open(os.path.join(CONKY_DIR, "conky-sessionfile"), encoding="utf-8") as fh:
            found = re.findall(r"conky (?:\S+ )*?(?:-c|--config) ['\"]?([^\s'\"&;]+)", fh.read())
    except OSError:
        return
    for path in (os.path.expanduser(os.path.expandvars(f)) for f in found):
        if os.path.isfile(path):
            pin_head(path)


def bar_reserve(path: str, align: str) -> int:
    """Pixels the bar takes at the edge this alignment sits at, 0 when there is no bar there.

    A conky without xinerama_head sits on the first monitor, so a bar on another output does not count.
    """
    if subprocess.run(["pgrep", "-x", "waybar"], capture_output=True, check=False).returncode:
        return 0
    edge = mbwl_conf.get("bar", "edge", "top")
    if align.split("_")[0] != edge:
        return 0
    output = mbwl_conf.get("bar", "output", "*")
    head = int(conf_get(path, "xinerama_head") or 0)
    names = monitor_names()
    if output != "*" and names and output != names[min(head, len(names) - 1)]:
        return 0
    margin = int(mbwl_conf.get("bar", "margin", "0")) if mbwl_conf.get("bar", "floating", "false") == "true" else 0
    return int(mbwl_conf.get("bar", "thickness", "30")) + margin


NEXT_GAP = 10


def running_configs() -> list[str]:
    """Config files of the running conkies, in the order they were started."""
    found = re.findall(r"^\d+ conky -c (\S+)$", run("pgrep", "-af", "^conky -c"), re.M)
    return [p for p in dict.fromkeys(found) if os.path.isfile(p)]


def window_of(path: str) -> dict[str, int]:
    """X, Y, WIDTH and HEIGHT of the window of a running conky, found by its own_window_title; empty when it is not there."""
    title = conf_get(path, "own_window_title")
    for line in run("xwininfo", "-root", "-tree").splitlines():
        m = re.search(r'"([^"]*)": \(.*?\)\s+(\d+)x(\d+)\+(-?\d+)\+(-?\d+)\s', line + " ")
        if title and m and m.group(1) == title:
            return dict(zip(("WIDTH", "HEIGHT", "X", "Y"), map(int, m.groups()[1:])))
    return {}


def border_offset(path: str) -> int:
    """Conky draws the window this far up and left of gap_x and gap_y when it has borders."""
    if conf_get(path, "draw_borders") != "true":
        return 0
    return sum(int(conf_get(path, k) or 0) for k in ("border_inner_margin", "border_outer_margin", "border_width"))


def head_of(path: str) -> tuple[int, int, int, int]:
    """X, Y, width and height of the monitor the conky is placed on (xinerama_head, default the first)."""
    heads = re.findall(r"^\s*\d+:\s+\S+\s+(\d+)/\d+x(\d+)/\d+\+(-?\d+)\+(-?\d+)\s", run("xrandr", "--listmonitors"), re.M)
    if not heads:
        return (0, 0, 0, 0)
    w, h, x, y = map(int, heads[min(int(conf_get(path, "xinerama_head") or 0), len(heads) - 1)])
    return (x, y, w, h)


def place_next_to(path: str, other: str, side: str) -> bool:
    """Right, left, above or below the other conky.

    Beside it the top (or the bottom, for a conky at the bottom) lines up; above or below it the left, right or middle line
    follows the other conky's alignment. False when there is no room on the monitor.
    """
    mine, theirs = window_of(path), window_of(other)
    hx, hy, hw, hh = head_of(path)
    if not mine or not theirs or not hh:
        return False
    align = conf_get(other, "alignment")
    bottom = align.startswith("bottom")
    if side in ("right", "left"):
        x = theirs["X"] + theirs["WIDTH"] + NEXT_GAP if side == "right" else theirs["X"] - mine["WIDTH"] - NEXT_GAP
        y = theirs["Y"] + theirs["HEIGHT"] - mine["HEIGHT"] if bottom else theirs["Y"]
    else:
        if align.endswith("right"):
            x = theirs["X"] + theirs["WIDTH"] - mine["WIDTH"]
        elif align.endswith("middle"):
            x = theirs["X"] + (theirs["WIDTH"] - mine["WIDTH"]) // 2
        else:
            x = theirs["X"]
        y = theirs["Y"] - mine["HEIGHT"] - NEXT_GAP if side == "above" else theirs["Y"] + theirs["HEIGHT"] + NEXT_GAP
    if x < hx or (side in ("above", "below") and (y < hy or y + mine["HEIGHT"] > hy + hh)):
        return False
    off = border_offset(path)
    conf_set(path, "gap_x", str(x - hx + off))
    if bottom:
        conf_set(path, "alignment", "bottom_left", quote=True)
        conf_set(path, "gap_y", str(hy + hh - (y + mine["HEIGHT"]) + off))
    else:
        conf_set(path, "alignment", "top_left", quote=True)
        conf_set(path, "gap_y", str(y - hy + off))
    return True


def set_position(path: str, align: str) -> None:
    gx, gy = GAPS[align]
    reserve = bar_reserve(path, align)
    if reserve:
        gy = reserve + 30
    conf_set(path, "alignment", align, quote=True)
    conf_set(path, "gap_x", str(gx))
    conf_set(path, "gap_y", str(gy))


def set_border_width(path: str, width: int) -> None:
    outer = 7 if width == 1 else width // 2
    conf_set(path, "border_width", str(width))
    conf_set(path, "border_outer_margin", str(outer))
    conf_set(path, "border_inner_margin", str(8 if width == 1 else 10 - outer))
    conf_set(path, "draw_borders", "true")


def set_shades(path: str, mode: str) -> None:
    conf_set(path, "draw_shades", "true" if mode == "shadow" else "false")
    conf_set(path, "draw_outline", "true" if mode == "outline" else "false")


def font_of(path: str) -> tuple[str, int]:
    m = re.match(r"([^:]*)(?::.*?size=(\d+))?", conf_get(path, "font"))
    return (m.group(1), int(m.group(2) or 0)) if m else ("", 0)


def set_font(path: str, family: str = "", size: int = 0) -> None:
    cur_family, cur_size = font_of(path)
    rest = re.sub(r"^[^:]*:?", "", conf_get(path, "font"))
    new = f"size={size or cur_size}"
    rest = re.sub(r"size=\d+", new, rest) if "size=" in rest else f"{rest}:{new}" if rest else new
    conf_set(path, "font", f"{family or cur_family}:{rest}", quote=True)


SCHEME_DIR = os.path.join(os.environ.get("XDG_DATA_HOME", os.path.expanduser("~/.local/share")), "musbox", "conky-schemes")
COLOR_KEYS = [("default_color", "Border"), ("color0", "Text"), ("color1", "Text alt"), ("color2", "Bars and graphs"), ("color3", "Bigger text"),
              ("color8", "Extra 1"), ("color9", "Extra 2"), ("own_window_colour", "Background"), ("default_shade_color", "Shadow"),
              ("default_outline_color", "Outline")]
CLOCK_LABELS = {"color8": "Time", "color9": "Date"}
SCHEME_FLAGS = ("own_window_transparent", "draw_shades", "draw_outline", "draw_borders", "border_width", "stippled_borders")
FOLLOW_MODES = (("", "Off"), ("dark", "Dark background"), ("light", "Light background"))


@functools.cache
def colors_module():
    """mbwl-colors has no .py name, so load it by path."""
    from importlib import machinery, util
    path = os.path.join(os.path.dirname(os.path.realpath(__file__)), "mbwl-colors")
    spec = util.spec_from_loader("mbwl_colors", machinery.SourceFileLoader("mbwl_colors", path))
    mod = util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def scheme_of(bg: str, fg: str, accents: list[str], border: str) -> dict[str, str]:
    """Conky colors like Mabox: border, text (color0), text alt, bars and graphs, bigger text, background."""
    a = (accents + [accents[-1]] * 3)[:3] if accents else [fg] * 3
    return {"default_color": border, "color0": fg, "color1": a[0], "color2": a[1], "color3": a[2], "color8": fg, "color9": a[0],
            "own_window_colour": bg, "default_shade_color": bg, "default_outline_color": bg}


def spread(mod, accents: list[str]) -> list[str]:
    """Three accents: a flat palette has one, but the bars and big text still need another tone."""
    accents = list(accents)
    for i, shift in ((1, 0.08), (2, -0.08)):
        if len(accents) <= i or accents[i] in accents[:i]:
            h, s_, l = mod.hsl(accents[0])
            if s_ < 0.05:  # a gray has no hue to shift
                step = 0.1 if l < 0.5 else -0.1
                accents[i:i + 1] = [mod.hexc(h, s_, mod.clamp(l + step * i, 0, 1))]
            else:
                accents[i:i + 1] = [mod.hexc((h + shift) % 1.0, s_, l)]
    return accents


def scheme_from(colors: list[str], fit: bool, light: bool = False, style: str = "calm") -> dict[str, str]:
    """A scheme from palette or wallpaper colors; light swaps the dark background and light text."""
    mod = colors_module()
    d = mod.derive(colors, fit, style)
    rest = sorted((c for c in set(colors) if c not in (d["bg"], d["fg"], d["accent"]) and 0.3 <= mod.hsl(c)[2] <= 0.85),
                  key=lambda c: -mod.hsl(c)[1])
    accents, bg, fg, border = [d["accent"]] + rest[:2], d["bg"], d["fg"], d["border"]
    accents = spread(mod, accents)
    if light:
        bg, fg = fg, bg
        h, s_, l = mod.hsl(bg)
        border = mod.hexc(h, s_, mod.clamp(l - 0.15, 0, 1))
        accents = [mod.hexc(h2, s2, min(l2, 0.4)) for h2, s2, l2 in map(mod.hsl, accents)]
    return scheme_of(bg, fg, accents, border)


def desktop_scheme() -> dict[str, str]:
    cur = mbwl_profile.colors_for("conky")
    return scheme_of(cur["bg"], cur["fg"], spread(colors_module(), [cur["accent"]]), cur["border"])


def desktop_colors() -> list[str]:
    cur = mbwl_profile.colors_for("conky")
    return [cur[k] for k in ("bg", "bg_alt", "border", "fg", "accent")]


def follow_key(path: str) -> str:
    return os.path.basename(path).removesuffix(".conkyrc")


def follow_of(path: str) -> str:
    """dark or light when the conky follows the wallpaper, "" when it keeps its own colors."""
    mode = mbwl_conf.section("conky_colors").get(follow_key(path), "")
    return mode if mode in ("dark", "light") else ""


def set_follow(path: str, mode: str) -> None:
    values = dict(mbwl_conf.section("conky_colors"))
    if mode:
        values[follow_key(path)] = mode
    else:
        values.pop(follow_key(path), None)
    mbwl_conf.save("conky_colors", values)


def has_badge(path: str) -> bool:
    """A logo inside a bigger conky (sysinfo)."""
    return "${image ${template0} -p " in text_of(path)


def follows_logo(path: str) -> bool:
    return mbwl_conf.section("conky_logo").get(follow_key(path)) == "on"


def logo_conky() -> str:
    """The running logo conky, else any in the conky folder, "" without one."""
    found = running_configs() + sorted(glob.glob(os.path.join(CONKY_DIR, "*.conkyrc")), key=str.lower)
    return next((p for p in found if kind_of(p) == "logo"), "")


def sync_followers(source: str = "") -> list[str]:
    """Give the following conkies the image of the logo conky; returns the ones that changed."""
    followers = [p for p in glob.glob(os.path.join(CONKY_DIR, "*.conkyrc")) if has_badge(p) and follows_logo(p)]
    source = source or (logo_conky() if followers else "")
    image = tpl_get(source, 0) if source else ""
    return [p for p in followers if image and tpl_get(p, 0) != image and tpl_set(p, 0, image)]


def set_logo_follow(path: str, on: bool) -> None:
    values = dict(mbwl_conf.section("conky_logo"))
    if on:
        values[follow_key(path)] = "on"
        mbwl_conf.save("conky_logo", values)
        sync_followers()
    else:
        values.pop(follow_key(path), None)
        mbwl_conf.save("conky_logo", values)
        tpl_set(path, 0, mbwl_logo.conky_link())


def wall_scheme(light: bool) -> dict[str, str]:
    mod = colors_module()
    wall = mod.saved_wall()
    try:
        return scheme_from(mod.wall_colors(wall), True, light, mod.current_style()) if os.path.isfile(wall) else {}
    except (SystemExit, OSError, subprocess.SubprocessError):
        return {}


def recolor_all() -> None:
    """The conkies that follow the wallpaper get its colors again; the others keep theirs."""
    schemes: dict[str, dict[str, str]] = {}
    for path in glob.glob(os.path.join(CONKY_DIR, "*.conkyrc")):
        mode = follow_of(path)
        if mode:
            scheme = schemes.setdefault(mode, wall_scheme(mode == "light"))
            if scheme:
                apply_scheme(path, scheme)


def apply_scheme(path: str, scheme: dict[str, str]) -> None:
    """Set the scheme's colors; a conky only gets the keys it already uses, and always its border color."""
    for key, value in scheme.items():
        if key in SCHEME_FLAGS:
            if conf_get(path, key):
                conf_set(path, key, value)
        elif key == "default_color":
            # only a conky with borders and a color0 uses default_color as the border; otherwise it is the text
            border = conf_get(path, "color0") and conf_get(path, "draw_borders") == "true"
            conf_set(path, key, value if border or "color0" not in scheme else scheme["color0"], quote=True)
        elif conf_get(path, key):
            conf_set(path, key, value, quote=True)


def current_scheme(path: str) -> dict[str, str]:
    return {k: v for k in [c[0] for c in COLOR_KEYS] + list(SCHEME_FLAGS) if (v := conf_get(path, k))}


def saved_schemes() -> list[str]:
    try:
        return sorted(f[:-7] for f in os.listdir(SCHEME_DIR) if f.endswith(".scheme"))
    except OSError:
        return []


def save_scheme(name: str, scheme: dict[str, str]) -> None:
    name = re.sub(r"[^\w. -]", "", name).strip()
    if not name:
        return
    os.makedirs(SCHEME_DIR, exist_ok=True)
    with open(os.path.join(SCHEME_DIR, name + ".scheme"), "w", encoding="utf-8") as fh:
        fh.write("".join(f"{k}={v}\n" for k, v in scheme.items()))


def load_scheme(name: str) -> dict[str, str]:
    with open(os.path.join(SCHEME_DIR, name + ".scheme"), encoding="utf-8") as fh:
        return dict(line.strip().split("=", 1) for line in fh if "=" in line)


TIME_FORMATS = [("%H:%M", "24 hour"), ("%I:%M %p", "12 hour"), ("%I:%M", "12 hour without am/pm"), ("%H.%M", "24 hour with a dot")]
DATE_FORMATS = [("%x", "Locale date"), ("%A %B %d", "Weekday month day"), ("%a %d %b", "Short"), ("%d-%m-%Y", "dd-mm-yyyy"), ("%Y-%m-%d", "yyyy-mm-dd")]
TIME_SIZES, DATE_SIZES, LOGO_SIZES = (48, 64, 80, 96, 128), (12, 14, 16, 20, 24), (48, 64, 96, 128, 192)
NET_WORDS = r"(?:downspeed|upspeed|downspeedgraph|upspeedgraph|totaldown|totalup|addr)"


def text_of(path: str) -> str:
    try:
        with open(path, encoding="utf-8") as fh:
            return fh.read()
    except OSError:
        return ""


def kind_of(path: str) -> str:
    """clock, logo or network, from what the conky shows; "" for any other conky."""
    text = text_of(path)
    if "${time ${template0}}" in text:
        return "clock"
    if "${image ${template0} -s ${template1}}" in text:
        return "logo"
    if re.search(rf"\$\{{{NET_WORDS} [^\s}}]+", text):
        return "network"
    return ""


def tpl_get(path: str, n: int) -> str:
    m = re.search(rf"^\s*template{n}\s*=\s*\[\[(.*?)\]\]", text_of(path), re.M)
    return m.group(1) if m else ""


def tpl_set(path: str, n: int, value: str) -> bool:
    """False when the config has no such template."""
    text = text_of(path)
    new, hits = re.subn(rf"^(\s*template{n}\s*=\s*\[\[).*?(\]\])", lambda m: m.group(1) + value + m.group(2), text, count=1, flags=re.M)
    if not hits:
        return False
    tmp = path + ".new"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(new)
    os.replace(tmp, path)
    return True


def flag_file(name: str) -> str:
    return os.path.join(CONKY_DIR, "menuscripts", "." + name)


def toggle_flag(name: str) -> None:
    f = flag_file(name)
    if os.path.exists(f):
        os.remove(f)
    else:
        os.makedirs(os.path.dirname(f), exist_ok=True)
        open(f, "w").close()


def net_device(path: str) -> str:
    m = re.search(rf"\$\{{{NET_WORDS} ([^\s}}]+)", text_of(path))
    return m.group(1) if m else ""


def net_devices() -> list[str]:
    return [d for d in re.findall(r"^\d+: ([^:@]+)", run("ip", "-o", "link"), re.M) if d != "lo"]


def set_net_device(path: str, device: str) -> None:
    old = net_device(path)
    if not old:
        return
    text = text_of(path)
    head, sep, body = text.partition("conky.text")
    body = re.sub(rf"(?<![\w-]){re.escape(old)}(?![\w-])", device, body)
    tmp = path + ".new"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(head + sep + body)
    os.replace(tmp, path)


def pick_point() -> str:
    """Wait for a click on the screen; run() would stop slurp after 5 s."""
    return subprocess.run(["slurp", "-p", "-f", "%x %y"], capture_output=True, text=True, check=False).stdout


def swatch(color: str, text: str = "      ") -> str:
    """Pango markup: text on a background of that color, in black or white."""
    r, g, b = (int(color[i:i + 2], 16) for i in (1, 3, 5))
    fg = "#000000" if 0.299 * r + 0.587 * g + 0.114 * b > 140 else "#ffffff"
    return f'<span background="{color}" foreground="{fg}">{text}</span>'


def strip(colors: list[str]) -> str:
    """Colors as a row of swatches."""
    return " ".join(swatch(c, "  ") for c in dict.fromkeys(colors))


def scheme_colors(scheme: dict[str, str]) -> list[str]:
    keys = ("own_window_colour", "default_color", "color0", "color1", "color2", "color3")
    return [scheme[k] for k in keys if re.fullmatch(r"#[0-9A-Fa-f]{6}", scheme.get(k, ""))]


def pick_color(path: str, key: str) -> None:
    out = subprocess.run(["yad", "--color", f"--init-color={conf_get(path, key) or '#ffffff'}"], capture_output=True, text=True, check=False).stdout.strip()
    if re.fullmatch(r"#[0-9A-Fa-f]{6}", out):
        set_follow(path, "")
        conf_set(path, key, out.lower(), quote=True)
        restart_one(path)


def restart_one(path: str) -> None:
    """Start the conky again; it is not painted when it starts right after the old one."""
    pin_head(path)
    script = ('pkill -f -x "conky -c $2"; for _ in $(seq 30); do pgrep -f -x "conky -c $2" >/dev/null || break; sleep 0.1; done; '
              'pkill -9 -f -x "conky -c $2"; sleep 1; exec conky -c "$1"')
    subprocess.Popen(["sh", "-c", script, "sh", path, re.escape(path)], start_new_session=True, stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def edit_menu(name: str) -> None:
    csv = os.path.join(CONKY_DIR, "menuscripts", name + ".csv")
    if not (os.path.exists(csv) and os.path.getsize(csv)):
        os.makedirs(os.path.dirname(csv), exist_ok=True)
        with open(csv, "w", encoding="utf-8") as fh:
            fh.write(MENU_TEMPLATE)
    subprocess.Popen(["geany", csv], start_new_session=True)


SESSION = os.path.join(CONKY_DIR, "conky-sessionfile")


def session_lines() -> list[str]:
    try:
        with open(SESSION, encoding="utf-8") as fh:
            return fh.read().splitlines()
    except OSError:
        return []


def in_line(path: str, line: str) -> bool:
    return bool(re.search(r"(^|[/\s'\"])" + re.escape(os.path.basename(path)) + r"(?=[\s'\"&;]|$)", line))


def write_session(lines: list[str]) -> None:
    os.makedirs(os.path.dirname(SESSION), exist_ok=True)
    with open(SESSION, "w", encoding="utf-8") as fh:
        fh.write("".join(line + "\n" for line in lines))


def stop_one(path: str) -> None:
    subprocess.run(["pkill", "-f", "-x", f"conky -c {re.escape(path)}"], check=False)
    lines = session_lines()
    if lines:
        write_session([line for line in lines if not in_line(path, line)])


def start_one(path: str) -> None:
    """Start a conky on the right monitor and keep it in the session file."""
    pin_head(path)
    lines = session_lines()
    if not any(in_line(path, line) for line in lines):
        home = os.path.expanduser("~")
        shown = "~" + path[len(home):] if path.startswith(home + os.sep) else path
        write_session(lines + [f"conky -c {shlex.quote(path) if re.search(r'[^\w~/.@%+=:,-]', shown) else shown} & sleep .5"])
    subprocess.Popen(["conky", "-c", path], start_new_session=True, stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def manager_csv() -> str:
    """Every conky in the conky folder, checked when it runs; a click starts or stops it."""
    running = {os.path.realpath(p) for p in running_configs()}
    out = ["^sep(Conkies)"]
    for path in sorted(glob.glob(os.path.join(CONKY_DIR, "*.conkyrc")), key=str.lower):
        on = os.path.realpath(path) in running
        out.append(switch(menu_item(mark(on) + name_of(path).replace("_", " ").replace(",", " "), "mbwl-conky", "manage", "stop" if on else "start", path)))
    out += ["^sep(Session)", menu_item("Start the session", "mbwl-conky", "manage", "start-all"),
            menu_item("Reload all", "mbwl-conky", "manage", "reload-all"), menu_item("Stop all", "mbwl-conky", "manage", "stop-all"),
            "^sep()", menu_item("Open the folder", "mbwl-conky", "manage", "folder")]
    return "\n".join(out) + "\n"


def manage(argv: list[str]) -> None:
    cmd = argv[0]
    if cmd == "folder":
        subprocess.Popen(["xdg-open", CONKY_DIR], start_new_session=True)
        return
    if cmd == "start" and len(argv) > 1:
        start_one(argv[1])
    elif cmd == "stop" and len(argv) > 1:
        stop_one(argv[1])
    elif cmd == "start-all":
        pin_session()
        if os.path.isfile(SESSION):
            script = 'pkill -x conky; for _ in $(seq 30); do pgrep -x conky >/dev/null || break; sleep 0.1; done; sleep 1; ' + mbwl_conf.START_SESSION
            subprocess.Popen(["sh", "-c", script, "sh", SESSION], start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    elif cmd == "stop-all":
        subprocess.run(["pkill", "-x", "conky"], check=False)
    elif cmd == "reload-all":
        for path in running_configs():
            restart_one(path)
    else:
        return
    open_manager(delay=True, delay_s=4 if cmd == "reload-all" else 1.5)


def open_manager(delay: bool = False, delay_s: float = 1.5) -> None:
    """The menu is shown again after a choice so several conkies can be switched in one go."""
    wait = f"sleep {delay_s}; " if delay else ""
    subprocess.Popen(["sh", "-c", wait + "exec mbwl-menu --place other --csv-cmd 'mbwl-conky manager-csv'"], start_new_session=True,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def menu_item(label: str, *cmd: str) -> str:
    return f"{label},{' '.join(shlex.quote(c) if i else c for i, c in enumerate(cmd))}"


# settings that apply at once: the menu stays open and is built again. A dialog or an end of the conky closes it.
STAYS = ("toggle-file", "tpl", "clock-size", "logo-size", "logo-colors", "logo-style", "logo-follow", "net", "set", "border-width", "shades", "follow", "font", "scheme", "pos")
CLOSES = {"pick", "add", "save", "click"}


def stay(line: str) -> str:
    fields = line.split(",")
    words = fields[1].split() if len(fields) > 1 else []
    if len(words) < 2 or words[0] != "mbwl-conky" or words[1] not in STAYS or CLOSES & set(words[2:]):
        return line
    fields += [""] * (5 - len(fields))
    fields[4] = f"{fields[4]} keep=1 refresh=1".strip()
    return ",".join(fields)


def switch(line: str) -> str:
    """A menu_item with a mark() label, drawn as an on/off switch."""
    return line + ",,,toggle=1"


def mark(on: bool) -> str:
    return "\u2611  " if on else "\u2610  "


def radio(on: bool) -> str:
    return "\u25c9  " if on else "\u25cb  "


def menu_csv(path: str, view: str = "", arg: str = "") -> str:
    """The settings menu of one conky as menu csv; submenus are ^pipe() calls of this same function."""
    me = ["mbwl-conky"]

    def act(label: str, *args: str) -> str:
        return menu_item(label, *me, *args)

    def sub(label: str, name: str, *extra: str) -> str:
        return f"{label},^pipe(mbwl-conky menu {' '.join(shlex.quote(a) for a in (path, name, *extra))})"

    name = name_of(path)
    title = name.replace("_", " ")
    out: list[str] = []
    if view == "position":
        out += ["^sep(Position)", act("Click where it should go...", "pos", path, "click"), sub("Next to", "next"), sub("Screen corners and edges", "align")]
    elif view == "align":
        cur = conf_get(path, "alignment")
        out += ["^sep(Screen)"] + [act(radio(a == cur) + label, "pos", path, a) for a, label in ALIGNMENTS]
    elif view == "next":
        out.append("^sep(Next to)")
        for other in running_configs():
            if other != path:
                out.append(sub(name_of(other).replace("_", " ").replace(",", " "), "next-of", other))
        if len(out) == 1:
            out.append("No other conky is running,")
    elif view == "next-of":
        label = name_of(arg).replace("_", " ").replace(",", " ")
        out.append(f"^sep({label})")
        out += [act(label, "pos", path, "next", arg, side) for side, label in (("right", "To the right"), ("left", "To the left"), ("above", "Above"), ("below", "Below"))]
    elif view == "clock":
        out += ["^sep(Clock)", switch(act(mark(os.path.exists(flag_file("seconds"))) + "Show seconds", "toggle-file", path, "seconds")),
                switch(act(mark(os.path.exists(flag_file("date"))) + "Show the date", "toggle-file", path, "date")),
                sub("Time format", "clock-time"), sub("Date format", "clock-date"), sub("Size", "clock-size"),
                act("Time font...", "tpl-font", path, "2"), act("Date font...", "tpl-font", path, "3")]
    elif view == "clock-time":
        out += ["^sep(Time format)"] + [act(radio(tpl_get(path, 0) == f) + label, "tpl", path, "0", f) for f, label in TIME_FORMATS]
    elif view == "clock-date":
        out += ["^sep(Date format)"] + [act(radio(tpl_get(path, 1) == f) + label, "tpl", path, "1", f) for f, label in DATE_FORMATS]
    elif view == "clock-size":
        out.append("^sep(Time)")
        out += [act(radio(tpl_get(path, 4) == str(n)) + f"{n} px", "clock-size", path, str(n)) for n in TIME_SIZES]
        out.append("^sep(Date)")
        out += [act(radio(tpl_get(path, 6) == str(n)) + f"{n} px", "tpl", path, "6", str(n)) for n in DATE_SIZES]
    elif view == "logo":
        size = tpl_get(path, 1)
        out.append("^sep(Logo)")
        for name, label in mbwl_logo.LABELS.items():
            if name != "custom" or mbwl_logo.status()["custom"] == "true":
                out.append(act(radio(mbwl_logo.style() == name) + label, "logo-style", path, name) + "," + (mbwl_logo.path(name) or "image-x-generic"))
        out += [act("Add SVG...", "logo-style", path, "add") + ",list-add", act("Choose image...", "logo-image", path), "^sep(Size)"]
        out += [act(radio(size == f"{n}x{n}") + f"{n} px", "logo-size", path, str(n)) for n in LOGO_SIZES]
        fg, bg, reverse = colors_module().logo_settings()
        out.append("^sep(Logo colors)")
        for key, label, cur in (("fg", "Foreground", fg), ("bg", "Background", bg)):
            out += [act(radio(cur == "follow") + f"{label}: default", "logo-colors", path, key, "follow"),
                    act(radio(cur != "follow") + f"{label}: pick a color...", "logo-colors", path, key, "pick")]
        out.append(switch(act(mark(reverse) + "Reverse", "logo-colors", path, "reverse")))
    elif view == "badge":
        on = follows_logo(path)
        out += ["^sep(Logo)", switch(act(mark(on) + "Follow the logo conky", "logo-follow", path, "off" if on else "on"))]
    elif view == "network":
        cur = net_device(path)
        out += ["^sep(Device)"] + [act(radio(d == cur) + d, "net", path, d) for d in net_devices()]
    elif view == "borders":
        on = conf_get(path, "draw_borders") == "true"
        out += ["^sep(Borders)", switch(act(mark(on) + "Draw borders", "set", path, "draw_borders", "false" if on else "true")), "^sep(Width)"]
        width = conf_get(path, "border_width")
        out += [act(radio(width == str(w)) + f"{w} px", "border-width", path, str(w)) for w in (1, 2, 4, 6, 8, 10)]
        out.append("^sep(Dashes)")
        dash = conf_get(path, "stippled_borders")
        out += [act(radio(dash == str(d)) + ("solid" if d == 0 else f"{d} px"), "set", path, "stippled_borders", str(d)) for d in range(5)]
    elif view == "font":
        family, size = font_of(path)
        out += [f"^sep(Font: {family} {size})", act("Choose font...", "font", path, "pick"),
                act(f"Bigger ({size + 1} px)", "font", path, "size", str(size + 1)),
                act(f"Smaller ({max(size - 1, 1)} px)", "font", path, "size", str(max(size - 1, 1))), "^sep(Size)"]
        out += [act(radio(size == n) + f"{n} px", "font", path, "size", str(n)) for n in (14, 12, 11, 10, 9, 8)]
    elif view == "colors":
        mode = follow_of(path)
        out += ["^sep(Follow the wallpaper)"] + [act(radio(mode == m) + label, "follow", path, m or "off") for m, label in FOLLOW_MODES]
        out += ["^sep(Choose colors)", act("Desktop colors  " + strip(desktop_colors()), "scheme", path, "desktop"), sub("Palettes", "palettes"),
                sub("My schemes", "schemes"), "^sep(Pick a color)"]
        clock = kind_of(path) == "clock"
        for key, label in COLOR_KEYS:
            value = conf_get(path, key)
            if re.fullmatch(r"#[0-9A-Fa-f]{6}", value):
                out.append(act(f"{swatch(value)}  {CLOCK_LABELS.get(key, label) if clock else label}", "color", path, key))
    elif view == "palettes":
        names = subprocess.run(["mbwl-colors", "list"], capture_output=True, text=True, check=False).stdout.split()
        mod = colors_module()
        out.append("^sep(Palettes)")
        out += [act(f"{strip(mod.pal_colors(mod.find_pal(n)))}  {n}", "scheme", path, "pal", n) for n in names]
    elif view == "schemes":
        out += ["^sep(My schemes)", act("Save these colors...", "scheme", path, "save")]
        names = saved_schemes()
        out += [act(f"{strip(scheme_colors(load_scheme(n)))}  {n}", "scheme", path, "saved", n) for n in names]
        if names:
            out += ["^sep(Delete)"] + [act(n, "scheme", path, "delete", n) for n in names]
    else:
        out.append(f"^sep({title.capitalize()})")
        out.append(act("Edit the left click menu", "edit-menu", name) + ",document-edit")
        out.append("^sep()")
        out.append(sub("Position", "position"))
        trans = conf_get(path, "own_window_transparent") == "true"
        out.append(switch(act(mark(trans) + "Transparent", "set", path, "own_window_transparent", "false" if trans else "true")))
        out.append(sub("Borders", "borders"))
        shade = "shadow" if conf_get(path, "draw_shades") == "true" else "outline" if conf_get(path, "draw_outline") == "true" else "no"
        out.append(switch(act(mark(shade == "shadow") + "Shadow", "shades", path, "no" if shade == "shadow" else "shadow")))
        out.append(switch(act(mark(shade == "outline") + "Outline", "shades", path, "no" if shade == "outline" else "outline")))
        if conf_get(path, "font"):
            out.append(sub("Font", "font"))
        out.append(sub("Colors", "colors"))
        kind = kind_of(path)
        if kind:
            out.append(sub(kind.capitalize(), kind))
        if has_badge(path):
            out.append(sub("Logo", "badge"))
        out += ["^sep(Actions)", act("Edit " + title, "edit", path) + ",document-edit", act("Reload " + title, "reload", path),
                act("Stop " + title, "stop", path), act("Open conky manager", "manager")]
    return "\n".join(map(stay, out)) + "\n"


def apply_action(argv: list[str]) -> None:
    """The commands the menu items run; each one changes a config and starts that conky again."""
    cmd, path = argv[0], argv[1] if len(argv) > 1 else ""
    if cmd == "edit-menu":
        return edit_menu(path)
    if cmd == "edit":
        subprocess.Popen(["xdg-open", path], start_new_session=True)
        return
    if cmd == "stop":
        return stop_one(path)
    if cmd == "reload":
        return restart_one(path)
    if cmd == "pos":
        pin_head(path)
    if cmd == "pos" and argv[2] == "click":
        m = re.fullmatch(r"(\d+) (\d+)", pick_point().strip())
        if not m:
            return
        hx, hy, _, _ = head_of(path)
        off = border_offset(path)
        conf_set(path, "alignment", "top_left", quote=True)
        conf_set(path, "gap_x", str(max(int(m.group(1)) - hx, 0) + off))
        conf_set(path, "gap_y", str(max(int(m.group(2)) - hy, 0) + off))
    elif cmd == "pos" and argv[2] == "next":
        if not place_next_to(path, argv[3], argv[4]):
            return
    elif cmd == "pos":
        set_position(path, argv[2])
    elif cmd == "set":
        conf_set(path, argv[2], argv[3])
    elif cmd == "border-width":
        set_border_width(path, int(argv[2]))
    elif cmd == "shades":
        set_shades(path, argv[2])
    elif cmd == "color":
        return pick_color(path, argv[2])
    elif cmd == "tpl":
        if not tpl_set(path, int(argv[2]), argv[3]):
            return
    elif cmd == "clock-size":
        if not (tpl_set(path, 4, argv[2]) and tpl_set(path, 5, str(int(argv[2]) // 2))):
            return
    elif cmd == "logo-size":
        if not tpl_set(path, 1, f"{argv[2]}x{argv[2]}"):
            return
        conf_set(path, "minimum_width", argv[2])
        conf_set(path, "minimum_height", argv[2])
    elif cmd == "toggle-file":
        return toggle_flag(argv[2])  # the clock reads the flag at every update
    elif cmd == "tpl-font":
        out = subprocess.run(["yad", "--font", f"--fontname={tpl_get(path, int(argv[2]))} 12"], capture_output=True, text=True, check=False).stdout.strip()
        m = re.fullmatch(r"(.+?)\s+\d+", out)
        if not m:
            return
        if not tpl_set(path, int(argv[2]), re.sub(r"(\s+(Bold|Italic|Oblique|Light|Regular|Medium|Heavy|Thin|Book|Semi-Bold|Semi-Light|Condensed))+$", "", m.group(1))):
            return
    elif cmd == "logo-colors":
        subprocess.run(["mbwl-colors", "logo", *argv[2:]], check=False)
        return
    elif cmd == "logo-style":  # mbwl-logo points every logo conky at the new style and starts them again
        args = ["set", argv[2]]
        if argv[2] == "add":  # ask first: a cancel must leave the conkies alone
            src = mbwl_logo.pick()
            if not src:
                return
            args = ["add", src]
        tpl_set(path, 0, mbwl_logo.conky_link())  # a chosen image would hide the style
        sync_followers(path)
        subprocess.run(["mbwl-logo", *args], check=False)
        return
    elif cmd == "logo-image":
        out = subprocess.run(["yad", "--file", "--title=Choose an image", "--file-filter=Images | *.svg *.png *.jpg *.jpeg *.webp"],
                             capture_output=True, text=True, check=False).stdout.strip()
        if not os.path.isfile(out) or re.search(r"\s|\]\]|[}$]", out):
            return
        if not tpl_set(path, 0, out):
            return
        for other in sync_followers(path):
            if other in running_configs():
                restart_one(other)
    elif cmd == "logo-follow":
        set_logo_follow(path, argv[2] == "on")
    elif cmd == "net":
        set_net_device(path, argv[2])
    elif cmd == "scheme":
        kind, arg = argv[2], argv[3] if len(argv) > 3 else ""
        if kind == "save":
            out = subprocess.run(["yad", "--entry", "--title=Save colors", "--text=Name of the scheme:"], capture_output=True, text=True, check=False).stdout.strip()
            return save_scheme(out, current_scheme(path))
        if kind == "delete":
            try:
                os.remove(os.path.join(SCHEME_DIR, arg + ".scheme"))
            except OSError:
                pass
            return
        if kind == "desktop":
            scheme = desktop_scheme()
        elif kind == "pal":
            scheme = scheme_from(colors_module().pal_colors(colors_module().find_pal(arg)), False)
        elif kind == "saved":
            scheme = load_scheme(arg)
        else:
            return
        set_follow(path, "")
        apply_scheme(path, scheme)
    elif cmd == "follow" and argv[2] in ("off", "dark", "light"):
        set_follow(path, "" if argv[2] == "off" else argv[2])
        if argv[2] != "off":
            scheme = wall_scheme(argv[2] == "light")
            if not scheme:
                return
            apply_scheme(path, scheme)
    elif cmd == "font" and argv[2] == "size":
        set_font(path, size=int(argv[3]))
    elif cmd == "font" and argv[2] == "pick":
        family, size = font_of(path)
        out = subprocess.run(["yad", "--font", f"--fontname={family} {size}"], capture_output=True, text=True, check=False).stdout.strip()
        m = re.fullmatch(r"(.+?)\s+(\d+)", out)
        if not m:
            return
        family = re.sub(r"(\s+(Bold|Italic|Oblique|Light|Regular|Medium|Heavy|Thin|Book|Semi-Bold|Semi-Light|Condensed))+$", "", m.group(1))
        set_font(path, family=family, size=int(m.group(2)))
    else:
        return
    restart_one(path)


def right_click(config: str) -> None:
    if mbwl_conf.get("conky", "rightclick", "on") == "off":
        return
    subprocess.Popen(["mbwl-menu", "--at-pointer", "--csv-cmd", f"mbwl-conky menu {shlex.quote(config)}"], start_new_session=True)


def toggle() -> None:
    session = os.path.join(CONKY_DIR, "conky-sessionfile")
    if subprocess.run(["pgrep", "-x", "conky"], capture_output=True, check=False).returncode == 0:
        subprocess.run(["pkill", "-x", "conky"], check=False)
    elif os.path.isfile(session):
        pin_session()
        subprocess.Popen(["sh", "-c", mbwl_conf.START_SESSION, "sh", session], start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        subprocess.run(["notify-send", "Conky", "No " + session], check=False)


def main(argv: list[str]) -> None:
    if argv[:2] in (["click", "left"], ["click", "right"]):
        config = config_under_pointer()
        if config:
            (left_click if argv[1] == "left" else right_click)(config)
    elif argv[:1] == ["menu"] and len(argv) > 1:
        sys.stdout.write(menu_csv(argv[1], *argv[2:4]))
    elif argv[:1] in (["pos"], ["set"], ["border-width"], ["shades"], ["font"], ["color"], ["scheme"], ["follow"], ["tpl"], ["clock-size"], ["logo-size"], ["logo-colors"], ["logo-style"], ["toggle-file"], ["tpl-font"], ["logo-image"], ["logo-follow"], ["net"], ["edit-menu"], ["edit"], ["stop"], ["reload"]) and len(argv) > 1:
        apply_action(argv)
    elif argv[:1] == ["toggle"]:
        toggle()
    elif argv[:1] == ["pin"]:
        pin_session()
    elif argv[:1] == ["recolor"]:
        recolor_all()
    elif argv[:1] == ["manager"]:
        open_manager()
    elif argv[:1] == ["manager-csv"]:
        sys.stdout.write(manager_csv())
    elif argv[:1] == ["manage"] and len(argv) > 1:
        manage(argv[1:])
    elif argv[:1] == ["which"]:
        print(config_under_pointer())
    else:
        sys.exit(__doc__)



if __name__ == "__main__":
    main(sys.argv[1:])
