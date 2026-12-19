"""Banner image for the top of a menu, above the search field: a wallpaper picture with the menu name on it.

row(name) returns a menu csv row for mbwl-menu (`,,image,,banner=1 header=1`), or "" when headers are off.
[menu] header = thumb | both | logo | off, header_<name> overrides it for one menu, header_logo = path of an own logo.
  thumb  the wallpaper picture with the menu name (default)
  both   the same with the logo in the top left corner, in the accent color
  logo   no picture: the logo and the menu name on the menu color
"""
import glob
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import mbwl_cava  # noqa: E402
import mbwl_conf  # noqa: E402

W = 480
PHOTO_H, PLAIN_H, BARS_H = 270, 150, 110
MODES = ("thumb", "both", "logo", "off")
TITLES = {"start": "Mabox", "music": "Music"}
CACHE = os.path.join(os.environ.get("XDG_CACHE_HOME", os.path.expanduser("~/.cache")), "mabox-labwc-ce")


def mode(name: str) -> str:
    conf = mbwl_conf.section("menu")
    for key in ("header_" + name, "header"):
        if conf.get(key) in MODES:
            return conf[key]
    return "thumb"


def colors() -> dict[str, str]:
    out = {"accent": "#f5c400", "fg": "#cdcbcb", "bg_alt": "#2b303b"}
    try:
        with open(os.path.join(mbwl_conf.cfg_dir(), "colors.conf"), encoding="utf-8") as f:
            for line in f:
                k, sep, v = line.strip().partition("=")
                if sep and v:
                    out[k] = v
    except OSError:
        pass
    return out


def logo_path() -> str:
    own = os.path.expanduser(mbwl_conf.get("menu", "header_logo", ""))
    if own and os.path.isfile(own):
        return own
    found = (glob.glob("/usr/share/icons/*/scalable/apps/distributor-logo-mabox.svg")
             + glob.glob("/usr/share/icons/*/*/apps/distributor-logo-mabox.*") + glob.glob("/usr/share/pixmaps/distributor-logo-mabox.*"))
    return found[0] if found else ""


def hex_rgb(color: str) -> tuple[float, float, float]:
    c = color.lstrip("#")
    return tuple(int(c[i:i + 2], 16) / 255 for i in (0, 2, 4)) if len(c) == 6 else (0.5, 0.5, 0.5)


def rounded(cr, x: float, y: float, w: float, h: float, r: float = 6) -> None:
    cr.new_path()
    for cx, cy, a in ((x + w - r, y + r, -90), (x + w - r, y + h - r, 0), (x + r, y + h - r, 90), (x + r, y + r, 180)):
        cr.arc(cx, cy, r, a * 3.14159 / 180, (a + 90) * 3.14159 / 180)
    cr.close_path()


def logo_mask(pix, cairo, Gdk):
    """The logo as an alpha mask; an image without alpha (the Mabox logo is green on white) counts its dark parts."""
    mask = cairo.ImageSurface(cairo.FORMAT_ARGB32, pix.get_width(), pix.get_height())
    if pix.get_has_alpha():
        mcr = cairo.Context(mask)
        Gdk.cairo_set_source_pixbuf(mcr, pix, 0, 0)
        mcr.paint()
        return mask
    px, n, rs = pix.get_pixels(), pix.get_n_channels(), pix.get_rowstride()
    dark = [[255 - min(px[y * rs + x * n:y * rs + x * n + 3]) for x in range(pix.get_width())] for y in range(pix.get_height())]
    top = max(max(row) for row in dark) or 1
    mask.flush()
    data = mask.get_data()
    for y, row in enumerate(dark):
        for x, v in enumerate(row):
            data[y * mask.get_stride() + x * 4 + 3] = min(255, v * 255 // top)
    mask.mark_dirty()
    return mask


def render(name: str, show_logo: bool, show_thumb: bool, bars: bool, path: str, wallpaper: bool = True, calm: bool = False) -> None:
    import cairo
    import gi
    gi.require_version("Gdk", "3.0")
    gi.require_version("GdkPixbuf", "2.0")
    from gi.repository import Gdk, GdkPixbuf

    col = colors()
    source = os.path.expanduser(col.get("wallpaper", "")) if wallpaper else ""
    pix = None
    if show_thumb and source:
        try:
            pix = GdkPixbuf.Pixbuf.new_from_file_at_scale(source, W, PHOTO_H * 4, True)
        except Exception as exc:
            print(f"mbwl-header: {exc}", file=sys.stderr)
    only_bars = bars and not pix and not show_logo  # the music menu: the visualizer alone
    h = PHOTO_H if pix else BARS_H if only_bars else PLAIN_H
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, h)
    cr = cairo.Context(surf)
    cr.save()
    rounded(cr, 0, 0, W, h)
    cr.clip()
    if pix:
        scale = max(W / pix.get_width(), h / pix.get_height())
        pix = pix.scale_simple(int(pix.get_width() * scale) + 1, int(pix.get_height() * scale) + 1, GdkPixbuf.InterpType.BILINEAR)
        Gdk.cairo_set_source_pixbuf(cr, pix, (W - pix.get_width()) / 2, (h - pix.get_height()) / 2)
        cr.paint()
        shade = cairo.LinearGradient(0, h * 0.45, 0, h)  # keeps the name and the bars readable on a bright picture
        shade.add_color_stop_rgba(0, 0, 0, 0, 0)
        shade.add_color_stop_rgba(1, 0, 0, 0, 0.7)
        cr.set_source(shade)
        cr.paint()
    else:
        cr.set_source_rgb(*hex_rgb(col["bg_alt"]))
        cr.paint()
    cr.restore()

    pad = 18
    foot = h - pad
    if pix:  # the theme colors as a strip of dots under the name
        keys = [k for k in ("bg", "bg_alt", "border", "fg", "accent", "accent_fg") if k in col]
        for i, k in enumerate(keys):
            cr.arc(pad + 11 + i * 30, foot - 11, 11, 0, 6.2832)
            cr.set_source_rgb(*hex_rgb(col[k]))
            cr.fill_preserve()
            cr.set_source_rgba(1, 1, 1, 0.5)
            cr.set_line_width(1.5)
            cr.stroke()
        foot -= 34
    if not only_bars:
        cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(40)
        cr.set_source_rgb(1, 1, 1) if pix else cr.set_source_rgb(*hex_rgb(col["fg"]))
        cr.move_to(pad, foot)
        cr.show_text(TITLES.get(name, name.capitalize()))
    if show_logo and logo_path():
        try:
            lp = GdkPixbuf.Pixbuf.new_from_file_at_size(logo_path(), 64, 64)
            cr.set_source_rgb(*hex_rgb(col["accent"]))  # the logo's alpha is the shape, so it takes the theme color
            cr.mask_surface(logo_mask(lp, cairo, Gdk), pad, pad)
        except Exception as exc:
            print(f"mbwl-header: {exc}", file=sys.stderr)
    if bars:
        # on a plain background the bars sit right of the logo, on a picture below it
        left = pad + 80 if show_logo and not pix else pad
        top = 80 if show_logo and pix else 30
        base = h - pad if only_bars else foot - 50
        if only_bars:
            top = pad
        n = 32 if left == pad else 24
        step = (W - pad - left) / n
        stops = mbwl_cava.stops() or [col["accent"], col["fg"]]  # the cava bar colors, bottom to top
        stops = stops * 2 if len(stops) == 1 else stops
        fade = cairo.LinearGradient(0, base, 0, top)
        for i, c in enumerate(stops):
            fade.add_color_stop_rgb(i / (len(stops) - 1), *hex_rgb(c))
        cr.set_source(fade)
        for i in range(n):
            bh = 5 if calm else random.randint(8, max(9, base - top))
            cr.rectangle(left + i * step, base - bh, step * 0.6, bh)
        cr.fill()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    surf.write_to_png(path + ".tmp")
    os.replace(path + ".tmp", path)


def fresh(path: str) -> bool:
    """The image is newer than the settings, colors and code it was drawn from (the wallpaper changes colors.conf)."""
    try:
        made = os.path.getmtime(path)
        inputs = [os.path.join(mbwl_conf.cfg_dir(), f) for f in ("mbwl.conf", "colors.conf")] + [os.path.realpath(__file__)]
        return all(made > os.path.getmtime(f) for f in inputs if os.path.exists(f))
    except OSError:
        return False


def row(name: str, bars: bool = False, wallpaper: bool = True, calm: bool = False) -> str:
    """bars adds a visualizer (flat with calm); wallpaper=False draws no picture."""
    m = mode(name)
    if m == "off":
        return ""
    path = os.path.join(CACHE, "header-%s.png" % name)
    if "," in path:  # a comma would split the csv field
        return ""
    line = ",,%s,,banner=1 header=1" % path
    try:
        if not bars and fresh(path):
            return line
        render(name, m in ("both", "logo"), m in ("thumb", "both"), bars, path, wallpaper, calm)
    except Exception as exc:
        print(f"mbwl-header: {exc}", file=sys.stderr)
        return ""
    return line
