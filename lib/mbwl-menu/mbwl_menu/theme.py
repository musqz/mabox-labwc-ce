from .config import num, rgba


ROW_MARGIN = 6  # set here, not left to the GTK theme: banners are sized to the selection bar


def css(cfg: dict[str, str]) -> str:
    fam = cfg["font"].replace("px", "").rsplit(" ", 1)
    font = f'font-family: "{fam[0]}"; font-size: {fam[1]}px;' if len(fam) == 2 and fam[1].isdigit() else ""
    title = ""
    if cfg.get("title_font") or cfg.get("title_size"):
        size = cfg.get("title_size") or fam[-1]
        title = f'font-family: "{cfg.get("title_font") or fam[0]}"; font-size: {size}px; font-weight: bold;'
    fg = cfg["color_norm_fg"].split()[0]
    accent = cfg["color_sel_bg"].split()[0]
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
.menu list row.banner {{ padding-left: 0; padding-right: 0; padding-bottom: 8px; }}
.menu .bannerframe {{ border: {num(cfg, 'menu_border')}px solid {rgba(cfg['color_menu_border'])}; }}
.menu .paneltitle label {{ color: {rgba(cfg['color_norm_fg'])}; }}
.menu list row.sep separator.sepline {{ background: {rgba(cfg['color_sep_fg'])}; min-height: {num(cfg, 'sep_thickness')}px; min-width: 8px; border: none; margin: 0; }}
.menu list row.sep, .menu list row.sep label {{ color: {rgba(cfg['color_sep_fg'])}; min-height: {num(cfg, 'sep_height')}px; padding-top: 0; padding-bottom: 0; {title} }}
.menu list row.sep.bar {{ background: {rgba(fg + " 12")}; border-radius: {num(cfg, 'item_radius')}px; min-height: {max(num(cfg, 'sep_height'), num(cfg, 'item_height') - 6)}px; margin: 3px 0 1px 0; }}
.menu list row.sep.bar label {{ color: {rgba(accent + " 100")}; }}
.menu list row label.glyph {{ color: {rgba(accent + " 100")}; }}
.menu list row label.dot {{ color: {rgba(fg + " 45")}; }}
.menu list row:selected label.glyph, .menu list row:selected label.dot {{ color: {rgba(cfg['color_sel_fg'])}; }}
"""
