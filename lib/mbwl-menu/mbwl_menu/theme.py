from .config import num, rgba


ROW_MARGIN = 6  # set here, not left to the GTK theme: banners are sized to the selection bar


def mix(a: str, b: str, t: float) -> str:
    """t=0 gives a, t=1 gives b."""
    return "#" + "".join(f"{round(int(a[i:i + 2], 16) * (1 - t) + int(b[i:i + 2], 16) * t):02x}" for i in (1, 3, 5))


def contrast(a: str, b: str) -> float:
    def lum(h: str) -> float:
        parts = (int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))
        r, g, bl = (c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in parts)
        return 0.2126 * r + 0.7152 * g + 0.0722 * bl

    lo, hi = sorted((lum(a), lum(b)))
    return (hi + 0.05) / (lo + 0.05)


def title_band(bg: str, accent: str, fg: str) -> tuple[str, str]:
    """Fill and border of a title bar: the menu background tinted with the accent, paler until the text reads on it."""
    t = 0.4
    while t > 0.15 and contrast(mix(bg, accent, t), fg) < 4.5:
        t -= 0.03
    band = mix(bg, accent, t)
    return band, mix(band, accent, 0.35)


def css(cfg: dict[str, str]) -> str:
    fam = cfg["font"].replace("px", "").rsplit(" ", 1)
    font = f'font-family: "{fam[0]}"; font-size: {fam[1]}px;' if len(fam) == 2 and fam[1].isdigit() else ""
    title = ""
    if cfg.get("title_font") or cfg.get("title_size"):
        size = cfg.get("title_size") or fam[-1]
        title = f'font-family: "{cfg.get("title_font") or fam[0]}"; font-size: {size}px; font-weight: bold;'
    fg = cfg["color_norm_fg"].split()[0]
    accent = cfg["color_sel_bg"].split()[0]
    band, edge = title_band(cfg["color_menu_bg"].split()[0], accent, fg)
    return f"""
window {{ background: transparent; }}
.menu {{
  background: {rgba(cfg['color_menu_bg'])};
  border: {num(cfg, 'menu_border')}px solid {rgba(cfg['color_menu_border'])};
  border-radius: {num(cfg, 'menu_radius')}px;
  padding: {num(cfg, 'menu_padding_top')}px {num(cfg, 'menu_padding_right')}px {num(cfg, 'menu_padding_bottom')}px {num(cfg, 'menu_padding_left')}px;
  {font}
}}
.menu entry {{ background: transparent; color: {rgba(cfg['color_norm_fg'])}; border: none; box-shadow: none; }}
.menu list, .menu list row {{ background: transparent; }}
.menu list row {{
  color: {rgba(cfg['color_norm_fg'])};
  min-height: {num(cfg, 'item_height')}px;
  margin-left: {ROW_MARGIN}px;
  margin-right: {ROW_MARGIN}px;
  padding: {num(cfg, 'item_margin_y')}px {num(cfg, 'item_padding_x')}px;
  border-radius: {num(cfg, 'item_radius')}px;
}}
.menu list row, .menu list row:focus {{ outline: none; box-shadow: none; }}
.menu list row label {{ color: {rgba(cfg['color_norm_fg'])}; }}
.menu list row:selected {{
  background: {rgba(cfg['color_sel_bg'])};
  color: {rgba(cfg['color_sel_fg'])};
}}
.menu list row:selected label {{ color: {rgba(cfg['color_sel_fg'])}; }}
.menu list row.button {{ border: 1px solid {edge}; min-height: {num(cfg, 'item_height') * 3 // 2}px; margin-top: 2px; margin-bottom: 4px; }}
.menu list row.button:not(:selected) {{ background: {band}; }}
.menu list row.toggle {{ border: 1px solid {edge}; border-radius: 0; margin-top: 0; margin-bottom: 0; }}
.menu list row.toggle + row.toggle {{ border-top-width: 0; }}
.menu .switch {{ min-width: 32px; border: 1px solid {edge}; border-radius: 9px; padding: 2px; }}
.menu .switch .knob {{ min-width: 12px; min-height: 12px; border-radius: 6px; background: {rgba(fg + " 45")}; }}
.menu .switch.on {{ background: {rgba(accent + " 100")}; }}
.menu .switch.on .knob {{ background: {rgba(cfg['color_menu_bg'].split()[0] + " 100")}; }}
.menu list row:selected .switch {{ border-color: {rgba(cfg['color_sel_fg'])}; }}
.menu list row:selected .switch .knob {{ background: {rgba(cfg['color_sel_fg'])}; }}
.menu list row:selected .switch.on {{ background: {rgba(cfg['color_sel_fg'])}; }}
.menu list row:selected .switch.on .knob {{ background: {rgba(cfg['color_sel_bg'])}; }}
.menu list row.banner {{ padding-left: 0; padding-right: 0; padding-bottom: 8px; }}
.menu .bannerframe {{ border: {num(cfg, 'menu_border')}px solid {rgba(cfg['color_menu_border'])}; }}
.menu .paneltitle label {{ color: {rgba(cfg['color_norm_fg'])}; }}
.menu list row.sep separator.sepline {{ background: {rgba(cfg['color_sep_fg'])}; min-height: {num(cfg, 'sep_thickness')}px; min-width: 8px; border: none; margin: 0; }}
.menu list row.sep, .menu list row.sep label {{ color: {rgba(cfg['color_sep_fg'])}; min-height: {num(cfg, 'sep_height')}px; padding-top: 0; padding-bottom: 0; {title} }}
.menu list row.sep.bar {{ background: {band}; border: 1px solid {edge}; border-radius: {max(num(cfg, 'item_radius'), 2)}px; min-height: {max(num(cfg, 'sep_height'), num(cfg, 'item_height'))}px; margin: 6px {ROW_MARGIN}px 2px {ROW_MARGIN}px; }}
.menu list row.sep.bar label {{ color: {fg}; }}
.menu list row label.glyph, .menu list row image.glyph {{ color: {rgba(accent + " 100")}; }}
.menu list row label.dot {{ color: {rgba(fg + " 45")}; }}
.menu list row:selected label.glyph, .menu list row:selected image.glyph, .menu list row:selected label.dot {{ color: {rgba(cfg['color_sel_fg'])}; }}
"""
