"""Banner image for the top of a menu: the logo in the accent color, a wallpaper thumbnail and optional bars.

row(name) returns a menu csv row for mbwl-menu (`,,image,,banner=1`), or "" when headers are off.
[menu] header = both | logo | thumb | off, header_<name> overrides it for one menu, header_logo = path of an own logo.
"""
import glob
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import mbwl_conf  # noqa: E402

W, H = 480, 96
MODES = ("both", "logo", "thumb", "off")
CACHE = os.path.join(os.environ.get("XDG_CACHE_HOME", os.path.expanduser("~/.cache")), "mabox-labwc-ce")


def mode(name: str) -> str:
    conf = mbwl_conf.section("menu")
    for key in ("header_" + name, "header"):
        if conf.get(key) in MODES:
            return conf[key]
    return "both"


def colors() -> dict[str, str]:
    out = {"accent": "#f5c400", "fg": "#cdcbcb"}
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


def render(show_logo: bool, show_thumb: bool, bars: bool, path: str, image: str = "", wallpaper: bool = True, calm: bool = False) -> None:
    import cairo
    import gi
    gi.require_version("Gdk", "3.0")
    gi.require_version("GdkPixbuf", "2.0")
    from gi.repository import Gdk, GdkPixbuf

    col = colors()
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    cr = cairo.Context(surf)
    x0, x1 = 6, W - 6
    # with bars the picture is the background of the whole header and the bars sit in front of it
    th = H - 12
    tw = x1 - x0 if bars else int(H * 1.7)
    left = x1 - tw
    source = image or (os.path.expanduser(col.get("wallpaper", "")) if wallpaper else "")
    if show_thumb and source:
        try:
            pix = GdkPixbuf.Pixbuf.new_from_file_at_scale(source, tw, th * 4, True)
            scale = max(tw / pix.get_width(), th / pix.get_height())
            pix = pix.scale_simple(int(pix.get_width() * scale) + 1, int(pix.get_height() * scale) + 1, GdkPixbuf.InterpType.BILINEAR)
            cr.save()
            cr.new_path()
            r = 6
            for cx, cy, a in ((left + tw - r, 6 + r, -90), (left + tw - r, 6 + th - r, 0), (left + r, 6 + th - r, 90), (left + r, 6 + r, 180)):
                cr.arc(cx, cy, r, a * 3.14159 / 180, (a + 90) * 3.14159 / 180)
            cr.close_path()
            cr.clip()
            Gdk.cairo_set_source_pixbuf(cr, pix, left - (pix.get_width() - tw) / 2, 6 - (pix.get_height() - th) / 2)
            cr.paint()
            if bars:
                cr.set_source_rgba(0, 0, 0, 0.5)  # keeps the bars readable on a bright picture
                cr.paint()
            cr.restore()
            if not bars:
                x1 = left - 12
        except Exception:
            pass
    if show_logo and logo_path():
        try:
            pix = GdkPixbuf.Pixbuf.new_from_file_at_size(logo_path(), H - 12, H - 12)
            mask = cairo.ImageSurface(cairo.FORMAT_ARGB32, pix.get_width(), pix.get_height())
            if pix.get_has_alpha():
                mcr = cairo.Context(mask)
                Gdk.cairo_set_source_pixbuf(mcr, pix, 0, 0)
                mcr.paint()
            else:  # no alpha (the Mabox logo is green on white): the dark parts are the shape
                px, n, rs = pix.get_pixels(), pix.get_n_channels(), pix.get_rowstride()
                dark = [[255 - min(px[y * rs + x * n:y * rs + x * n + 3]) for x in range(pix.get_width())] for y in range(pix.get_height())]
                top = max(max(row) for row in dark) or 1
                mask.flush()
                data = mask.get_data()
                for y, row in enumerate(dark):
                    for x, v in enumerate(row):
                        data[y * mask.get_stride() + x * 4 + 3] = min(255, v * 255 // top)
                mask.mark_dirty()
            cr.set_source_rgb(*hex_rgb(col["accent"]))  # the logo's alpha is the shape, so it takes the theme color
            cr.mask_surface(mask, x0 + 6, (H - pix.get_height()) / 2)
            x0 += pix.get_width() + 18
        except Exception:
            pass
    if bars and x1 - x0 > 40:
        n = max(8, (x1 - x0) // 12)
        step = (x1 - x0) / n
        cr.set_source_rgba(*hex_rgb(col["accent"]), 0.9)
        for i in range(n):
            h = 5 if calm else random.randint(8, H - 24)
            cr.rectangle(x0 + i * step, H - 14 - h, step * 0.6, h)
        cr.fill()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    surf.write_to_png(path + ".tmp")
    os.replace(path + ".tmp", path)


def fresh(path: str) -> bool:
    """The image is newer than the settings and colors it was drawn from (the wallpaper changes colors.conf)."""
    try:
        made = os.path.getmtime(path)
        return all(made > os.path.getmtime(os.path.join(mbwl_conf.cfg_dir(), f)) for f in ("mbwl.conf", "colors.conf") if os.path.exists(os.path.join(mbwl_conf.cfg_dir(), f)))
    except OSError:
        return False


def row(name: str, bars: bool = False, image: str = "", wallpaper: bool = True, calm: bool = False) -> str:
    """image replaces the wallpaper in the thumbnail (album art); wallpaper=False leaves the thumbnail out without an image; calm draws flat bars."""
    m = mode(name)
    if m == "off":
        return ""
    path = os.path.join(CACHE, "header-%s.png" % name)
    if "," in path:  # a comma would split the csv field
        return ""
    try:
        if not bars and not image and fresh(path):
            return ",,%s,,banner=1" % path
        render(m in ("both", "logo"), m in ("both", "thumb"), bars, path, image, wallpaper, calm)
    except Exception as exc:
        print(f"mbwl-header: {exc}", file=sys.stderr)
        return ""
    return ",,%s,,banner=1" % path
