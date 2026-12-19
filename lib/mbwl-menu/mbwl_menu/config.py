"""mbwl-menurc: jgmenurc-style `key = value` file."""
import configparser
import os

DEFAULTS = {
    "menu_width": "220", "item_height": "20", "icon_size": "20",
    "font": "Ubuntu 12px", "menu_padding_top": "4", "menu_padding_right": "2",
    "menu_padding_bottom": "4", "menu_padding_left": "2", "menu_radius": "0",
    "menu_border": "1", "item_margin_y": "2", "item_padding_x": "8", "item_radius": "0",
    "sep_height": "5", "menu_margin_x": "4", "menu_margin_y": "32",
    "menu_halign": "left", "menu_valign": "top", "position_mode": "fixed",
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


NUMERIC = ("icon_size", "menu_border", "menu_radius", "item_radius", "menu_width", "item_height")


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
    for k in NUMERIC:
        if m.get(k, "").isdigit():
            cfg[k] = m[k]
    family, _, size = cfg["font"].rpartition(" ") if " " in cfg["font"] else (cfg["font"], "", "12px")
    family = m.get("font") or family
    size = m["font_size"] + "px" if m.get("font_size", "").isdigit() else size
    cfg["font"] = f"{family} {size}"


def apply_colors(cfg: dict[str, str], path: str) -> None:
    """Overlay colors.conf (written by mbwl-colors) on the color_* keys."""
    if not os.path.exists(path):
        return
    c = {}
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            if "=" in line:
                k, v = line.strip().split("=", 1)
                c[k] = v
    if "bg" not in c:
        return
    cfg.update({
        "color_menu_bg": f"{c['bg']} 95", "color_menu_border": f"{c['border']} 100",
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
