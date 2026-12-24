"""mbwl-menurc: jgmenurc-style `key = value` file."""
import configparser
import os
import re

DEFAULTS = {
    "menu_width": "220", "item_height": "20", "icon_size": "20",
    "font": "Ubuntu 12px", "menu_padding_top": "4", "menu_padding_right": "2",
    "menu_padding_bottom": "4", "menu_padding_left": "2", "menu_radius": "0",
    "menu_border": "1", "item_margin_y": "2", "item_padding_x": "8", "item_radius": "0",
    "sep_height": "5", "sep_thickness": "1", "sep_halign": "left", "menu_margin_x": "4", "menu_margin_y": "32",
    "menu_halign": "left", "menu_valign": "top", "position_mode": "fixed", "in_place": "false",
    "place_root": "pointer", "place_settings": "top", "place_exit": "top", "place_other": "center",
    "terminal_exec": "mbwl-term", "terminal_args": "-e",
    "color_menu_bg": "#2b303b 100", "color_menu_border": "#eeeeee 8",
    "color_norm_fg": "#8fa1b3 100", "color_sel_bg": "#8fa1b3 60",
    "color_sel_fg": "#2b303b 100", "color_sep_fg": "#8fa1b3 40",
}


def load(path: str | None) -> dict[str, str]:
    cfg = dict(DEFAULTS)
    if path and os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    cfg[k.strip()] = v.strip()
    return cfg


RANGES = {"icon_size": (0, 48), "menu_border": (0, 10), "menu_radius": (0, 30), "item_radius": (0, 20),
          "menu_width": (120, 600), "item_height": (14, 60), "panel_width": (160, 600), "sep_thickness": (0, 4)}  # same limits as mbwl-menucfg


def apply_conf(cfg: dict[str, str], path: str) -> None:
    """Overlay [menu] of mbwl.conf (written by mbwl-menucfg) on the menurc values."""
    p = configparser.ConfigParser(delimiters=("=",), interpolation=None, strict=False)
    try:
        p.read(path, encoding="utf-8")
    except (configparser.Error, OSError, UnicodeDecodeError):
        return
    if not p.has_section("menu"):
        return
    m = p["menu"]
    for k, (lo, hi) in RANGES.items():
        if m.get(k, "").isdigit() and lo <= int(m[k]) <= hi:
            cfg[k] = m[k]
    # a menurc font is "Family 12px"; without a size the whole string is the family
    parts = re.fullmatch(r"(.*?)\s*(\d+)(?:px)?", cfg["font"])
    family, size = (parts.group(1), parts.group(2)) if parts and parts.group(1) else (cfg["font"], "12")
    family = m.get("font") or family
    if re.fullmatch(r"[A-Za-z0-9 _.+-]{1,40}", m.get("title_font", "")):
        cfg["title_font"] = m["title_font"]
    if m.get("title_size", "").isdigit() and 8 <= int(m["title_size"]) <= 24:
        cfg["title_size"] = m["title_size"]
    for k in ("place_root", "place_settings", "place_exit", "place_other"):
        if m.get(k) in ("top", "center", "pointer") or (k == "place_settings" and m.get(k) in ("bottom", "left", "right")):
            cfg[k] = m[k]
    if m.get("menu_icons") in ("nerd", "solar"):
        cfg["menu_icons"] = m["menu_icons"]
    if m.get("frame_color") in ("accent", "fg"):
        cfg["frame_color"] = m["frame_color"]
    if m.get("sep_halign") in ("left", "center", "right"):
        cfg["sep_halign"] = m["sep_halign"]
    for k in ("panel_height", "settings_panel_height"):
        if m.get(k) in ("full", "top", "center", "bottom"):
            cfg[k] = m[k]
    for k in ("search", "apps_in_submenu", "grow"):
        if m.get(k) == "false":
            cfg[k] = "false"
    if m.get("in_place") == "true":
        cfg["in_place"] = "true"
    if re.fullmatch(r"[A-Za-z0-9_.+-]{1,40}", m.get("icon_theme", "")):
        cfg["icon_theme"] = m["icon_theme"]
    if m.get("profile") and all(re.fullmatch(r"#[0-9a-fA-F]{6}", m.get(f"pc_{k}", "")) for k in PROFILE_KEYS):
        cfg["profile"] = {k: m[f"pc_{k}"] for k in PROFILE_KEYS}
    if m.get("font_size", "").isdigit() and 8 <= int(m["font_size"]) <= 24:
        size = m["font_size"]
    cfg["font"] = f"{family} {size}px"


PROFILE_KEYS = ("bg", "border", "fg", "accent", "accent_fg")


def apply_colors(cfg: dict, path: str) -> None:
    """Overlay colors.conf (written by mbwl-colors) on the color_* keys; an own profile (mbwl-menucfg profile) wins."""
    c = {}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                if "=" in line:
                    k, v = line.strip().split("=", 1)
                    c[k] = v
    c.update(cfg.get("profile") or {})
    if "bg" not in c:
        return
    border = c[cfg["frame_color"]] if cfg.get("frame_color") in ("accent", "fg") else c["border"]
    cfg.update({
        "color_menu_bg": f"{c['bg']} 95", "color_menu_border": f"{border} 100",
        "color_norm_fg": f"{c['fg']} 100", "color_sel_bg": f"{c['accent']} 100",
        "color_sel_fg": f"{c['accent_fg']} 100", "color_sep_fg": f"{c['fg']} 50",
    })


def num(cfg: dict[str, str], key: str) -> int:
    try:
        return int(cfg[key])
    except ValueError:
        return int(DEFAULTS[key])


def rgba(value: str) -> str:
    """'#rrggbb NN' (alpha in percent) -> css rgba()."""
    parts = value.split()
    h = parts[0].lstrip("#")
    alpha = int(parts[1]) / 100 if len(parts) > 1 and parts[1].isdigit() else 1
    return f"rgba({int(h[0:2], 16)},{int(h[2:4], 16)},{int(h[4:6], 16)},{alpha:.2f})"
