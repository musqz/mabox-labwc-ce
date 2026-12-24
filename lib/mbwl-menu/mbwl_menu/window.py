import os
import re
import shlex
import subprocess
import sys
import threading
from dataclasses import replace

import cairo
import gi

gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
gi.require_version("Gtk", "3.0")
gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk, GtkLayerShell, Pango, PangoCairo  # noqa: E402

from . import glyphs, theme  # noqa: E402
from .config import num  # noqa: E402
from .csvparse import ROOT, Item, run_pipe  # noqa: E402


GAP = 2
SEARCH_TIMEOUT = 30.0
MAX_GROW = 640
THUMB_WIDTHS: dict[tuple[str, int], int] = {}


PIXBUFS: dict = {}


def label_text(text: str) -> str:
    """The text of a label without its Pango markup; a label that is not valid markup stays as it is."""
    if "<" in text or "&" in text:  # "A &amp; B" is markup without a tag
        try:
            return Pango.parse_markup(text, -1, "\0")[2]
        except GLib.Error:
            pass
    return text


def set_label(label: Gtk.Label, text: str) -> None:
    """Labels like <span bgcolor=...>keys</span> are shown as markup, anything else as plain text."""
    if label_text(text) != text:
        label.set_markup(text)
    else:
        label.set_text(text)


def switch_state(it: Item) -> tuple[bool | None, str]:
    """The state a leading ◉/○ or ☑/☐ mark stands for, drawn as a switch, and the text without the mark."""
    if it.desc[:2] in ("◉ ", "○ ", "☑ ", "☐ "):
        return it.desc[0] in "◉☑", it.desc[1:].lstrip()
    return None, it.desc


def banner_pixbuf(it: Item, width: int) -> GdkPixbuf.Pixbuf:
    """The picture of a banner at the width of the menu; with fit=1 it is never enlarged and at most 16:9 tall."""
    if not re.search(r"\bfit=1\b", it.meta):
        return GdkPixbuf.Pixbuf.new_from_file_at_scale(it.icon, width, -1, True)
    info = GdkPixbuf.Pixbuf.get_file_info(it.icon)
    return GdkPixbuf.Pixbuf.new_from_file_at_scale(it.icon, min(width, info[1]), min(width * 9 // 16, info[2]), True)


class Column:
    """One list of a menu level. The first column also holds the search entry."""

    def __init__(self, tag: str, width: int):
        self.tag = tag
        self.width = width
        self.rows: list[Item] = []
        self.open: int | None = None  # row index whose flyout is shown
        self.hover: int | None = None  # row index last handled by the pointer
        self.box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.box.get_style_context().add_class("menu")
        self.box.set_size_request(width, -1)
        self.list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.SINGLE)
        self.scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
        # GtkListBox and its rows have no window of their own, so they never see pointer motion
        self.events = Gtk.EventBox()
        self.events.set_visible_window(False)
        self.events.add_events(Gdk.EventMask.POINTER_MOTION_MASK)
        self.events.add(self.list)
        self.scroll.add(self.events)
        self.list.set_adjustment(self.scroll.get_vadjustment())
        self.box.pack_start(self.scroll, True, True, 0)


def search_sections(menus: dict[str, list[Item]], query: str, skip=()) -> list[tuple[str, list[Item]]]:
    """(tag, hits) per menu level with hits: items whose label has the query, or (from 3 characters) whose submenu entry or section title has it: "clock" finds the clock settings.

    Only the entry one level up counts, not the whole path."""
    context = len(query) >= 3

    parents = {}
    for items in menus.values():
        for it in items:
            if it.submenu or it.pipe:
                parents.setdefault(it.submenu or "pipe:" + it.pipe, label_text(it.desc).lower())
    seen, out = set(), []
    for tag, items in menus.items():
        if tag in skip:
            continue
        section, rows = "", []
        for it in items:
            if it.kind == "sep":
                section = label_text(it.desc).lower()
                continue
            cmd = it.cmd or (it.workdir if "toggle=1" in it.meta else "")  # a switch on a submenu row
            if it.kind == "item" and cmd and (it.desc, cmd) not in seen \
                    and (query in label_text(it.desc).lower() or (context and (query in parents.get(tag, "") or query in section))):
                seen.add((it.desc, cmd))
                rows.append(it)
        if rows:
            out.append((tag, rows))
    return out


def section_path(menus: dict[str, list[Item]], tag: str) -> str:
    """"Bar › Colors": the entries that lead to a menu level, without the root."""
    names, seen = [], {tag}
    while True:
        entry = next(((t, it) for t, items in menus.items() for it in items if (it.submenu or ("pipe:" + it.pipe if it.pipe else "")) == tag), None)
        if not entry or entry[0] in seen:
            break
        names.append(label_text(switch_state(entry[1])[1]))
        tag = entry[0]
        seen.add(tag)
    return " › ".join(reversed(names))


def is_sechead(it: Item) -> bool:
    return bool(re.search(r"\bsechead=1\b", it.meta))


def search_rows_grouped(menus: dict[str, list[Item]], query: str, skip=(), top=ROOT, drop=()) -> list[Item]:
    """The hits under one row per section; that row opens the whole section. `top` is the level the list shows, `drop` the hits left out."""
    rows = []
    for tag, hits in search_sections(menus, query, skip):
        hits = [i for i in hits if i not in drop]
        path = section_path(menus, tag)
        if hits and path and tag != top:
            rows.append(Item(desc=f"<b>{GLib.markup_escape_text(path)}</b>", submenu=tag, meta="sechead=1"))
        rows.extend(hits)
    return rows


def locate_pointer(timeout_ms: int = 400):
    """Wayland has no pointer query. Map a transparent surface over the output under the pointer
    and read where the compositor reports the pointer entering it. Returns (x, y, monitor) or None."""
    probe = Gtk.Window()
    GtkLayerShell.init_for_window(probe)
    GtkLayerShell.set_layer(probe, GtkLayerShell.Layer.OVERLAY)
    GtkLayerShell.set_exclusive_zone(probe, -1)
    GtkLayerShell.set_keyboard_mode(probe, GtkLayerShell.KeyboardMode.NONE)
    for edge in (GtkLayerShell.Edge.LEFT, GtkLayerShell.Edge.RIGHT, GtkLayerShell.Edge.TOP, GtkLayerShell.Edge.BOTTOM):
        GtkLayerShell.set_anchor(probe, edge, True)
    probe.set_app_paintable(True)
    probe.set_visual(probe.get_screen().get_rgba_visual())
    probe.add_events(Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.ENTER_NOTIFY_MASK)
    found: list = []

    def seen(_w, ev):
        if not found:
            mon = probe.get_display().get_monitor_at_window(probe.get_window())
            found.append((int(ev.x), int(ev.y), mon))
            Gtk.main_quit()
        return False

    probe.connect("enter-notify-event", seen)
    probe.connect("motion-notify-event", seen)
    probe.show_all()
    timer = GLib.timeout_add(timeout_ms, lambda: Gtk.main_quit())
    Gtk.main()
    if found:
        GLib.source_remove(timer)
    probe.destroy()
    return found[0] if found else None


def place_columns(widths: list[int], heights: list[int], rows: list[int], room: int, height: int, y0: int,
                  up: bool = False) -> tuple[list[int], list[int]]:
    """(distance from the anchored edge, y) per column; `rows` is the y of the open row within each column.

    A column goes next to its parent. Without room there it goes under it (above it when the menu opens upward),
    or under an earlier one. Only a screen without any free spot puts it over the first column."""
    offs, ys = [min(0, room - widths[0])], [y0]
    for i in range(1, len(widths)):
        w, h = widths[i], heights[i]
        side = max(0, min(ys[i - 1] + rows[i - 1], height - h))
        spots = [(offs[i - 1] + widths[i - 1] + GAP, side)]
        for j in range(i - 1, -1, -1):
            x = max(0, min(offs[j], room - w))
            under, above = (x, ys[j] + heights[j] + GAP), (x, ys[j] - h - GAP)
            spots += [above, under] if up else [under, above]
        x, y = next(((x, y) for x, y in spots if 0 <= x <= room - w and 0 <= y <= height - h
                     and not any(x < a + c and a < x + w and y < b + d and b < y + h
                                 for a, b, c, d in zip(offs, ys, widths, heights))),
                    (max(0, min(offs[0], room - w)), side))
        offs.append(x)
        ys.append(y)
    return offs, ys


def far_column(offs: list[int], widths: list[int]) -> int | None:
    """The first column that is not next to its parent: the pointer has to cross other rows to reach it."""
    return next((i for i in range(1, len(offs)) if offs[i] != offs[i - 1] + widths[i - 1] + GAP), None)


class MenuWindow(Gtk.Window):
    def __init__(self, menus: dict[str, list[Item]], cfg: dict[str, str], tag: str = ROOT, at=None, reload=None, mon=None):
        super().__init__()
        self.menus, self.cfg, self.at, self.reload, self.mon = menus, cfg, at, reload, mon
        self.head_widget = None
        self.refreshing = False
        self.refresh_again = False
        self.glyph_font = self._glyph_font() if cfg.get("glyph_icons") == "true" else ""
        self.full_side = bool(cfg.get("menu_side")) and cfg.get("panel_height") not in ("top", "bottom")
        self.halign, self.valign = cfg["menu_halign"], cfg["menu_valign"]
        self.cols: list[Column] = []
        self.tag0 = tag
        self.active = 0
        self.close_timer = 0
        self.close_ci = 0
        self.far: int | None = None  # see far_column
        self.searches: set[str] = set()

        prov = Gtk.CssProvider()
        prov.load_from_data(theme.css(cfg).encode())
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov, Gtk.STYLE_PROVIDER_PRIORITY_USER)

        self._layer_shell()
        self.set_app_paintable(True)
        self.set_visual(self.get_screen().get_rgba_visual())

        self.fixed = Gtk.Fixed()
        self.add(self.fixed)
        # a narrow thumbnail column must not be held open by the entry
        self.entry = Gtk.Entry(width_chars=1)
        self.entry.connect("changed", self.on_search)
        self.entry.connect_after("draw", self.draw_hint)  # GTK hides a placeholder while the entry has focus
        self.connect("key-press-event", self.on_key)
        self.connect("focus-out-event", lambda *_: self.close_menu())
        self.connect("destroy", Gtk.main_quit)
        if self.full_side:
            self.connect_after("size-allocate", self.fill_side)
        self.add_column(tag)
        self.cols[0].box.pack_start(self.entry, False, False, 2)
        self.cols[0].box.reorder_child(self.entry, 0)
        self.set_header()
        self.entry.set_no_show_all(cfg.get("search") == "false")
        self.show_all()
        self.layout()

    def set_header(self) -> None:
        head = next((i for i in self.menus.get(self.tag0, []) if self.is_header(i)), None)
        if not head and self.tag0 != ROOT:  # the panel reopened on a submenu keeps its title
            head = next((i for i in self.menus.get(ROOT, []) if self.is_header(i) and "title=1" in i.meta), None)
            name = section_path(self.menus, self.tag0).split(" › ")[-1]
            if head and name:  # named after the submenu, not after the whole panel
                head = replace(head, desc=name)
        if head:  # a header row sits above the search field, outside the list
            try:
                if re.search(r"\btitle=1\b", head.meta):
                    widget = self.title_widget(head)
                else:
                    width = self.cols[0].width - 2 * (num(self.cfg, "menu_border") + num(self.cfg, "menu_padding_left"))
                    widget = Gtk.Image.new_from_pixbuf(banner_pixbuf(head, width))
            except Exception:
                return
            if self.head_widget:
                self.head_widget.destroy()
            self.head_widget = widget
            self.cols[0].box.pack_start(widget, False, False, 0)
            self.cols[0].box.reorder_child(widget, 0)
            widget.show_all()  # a title box holds a logo and a label

    def title_widget(self, it: Item) -> Gtk.Box:
        """The name of the menu (header=1 title=1: desc is the name, icon an image path), as tall as the search field."""
        height = max(self.entry.get_preferred_height()[0], num(self.cfg, "item_height"))
        box = Gtk.Box(spacing=8)
        box.get_style_context().add_class("paneltitle")
        box.set_size_request(-1, height)
        box.set_margin_start(num(self.cfg, "item_padding_x") + 2)
        if it.icon:
            try:
                size = height
                box.pack_start(Gtk.Image.new_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_size(it.icon, size, size)), False, False, 0)
            except GLib.Error:
                pass
        label = Gtk.Label(xalign=0, ellipsize=Pango.EllipsizeMode.END)
        label.set_markup(f"<b>{GLib.markup_escape_text(it.desc)}</b>")
        box.pack_start(label, True, True, 0)
        return box

    def schedule_refresh(self) -> None:
        """After a refresh=1 command: build the menu again, twice, since a player needs a moment to show its new state."""
        # a menu from files has nothing to reload, but its ^pipe() flyouts show settings
        if self.reload or any(col.tag.startswith("pipe:") for col in self.cols):
            for ms in (700, 2500):
                GLib.timeout_add(ms, self.refresh)

    def refresh(self) -> bool:
        if self.refreshing:
            self.refresh_again = True  # run once more when the job in flight is done
        else:
            self.refreshing = True
            threading.Thread(target=self._refresh_job, daemon=True).start()
        return False

    def _refresh_job(self) -> None:
        open_pipes = [col.tag for col in self.cols if col.tag.startswith("pipe:") and col.tag not in self.searches]
        try:
            new = self.reload() if self.reload else {t: m for t, m in self.menus.items() if not t.startswith("pipe:") or t in self.searches}
            for tag in open_pipes:  # an open ^pipe() flyout is run again: its rows may point at things that moved
                new[tag] = run_pipe(tag[5:])
        except Exception:
            new = None
        GLib.idle_add(self._refresh_done, new)

    def _refresh_done(self, new) -> bool:
        self.refreshing = False
        if self.refresh_again:
            self.refresh_again = False
            self.refresh()
        if not new or not self.get_realized():
            return False
        for tag, items in self.menus.items():
            if tag in self.searches:  # a search result stays until the text changes
                new.setdefault(tag, items)
        self.menus = new
        self.set_header()
        for ci, col in enumerate(self.cols):
            if ci >= len(self.cols):
                break
            sub = col.rows[col.open].submenu if col.open is not None and col.open < len(col.rows) else None
            sel = col.list.get_selected_row()
            was = col.rows[sel.get_index()] if sel and sel.get_index() < len(col.rows) else None
            index = sel.get_index() if was else None
            col.width = self.col_width(col.tag)  # a new title may be wider; banners scale to it
            col.box.set_size_request(col.width, -1)
            self.fill(col)
            if sub:
                col.open = next((n for n, it in enumerate(col.rows) if it.submenu == sub), None)
                if col.open is None:
                    self.close_after(ci)
            if was:  # the same row by what it says and does: rows above it may have come or gone
                n = next((n for n, it in enumerate(col.rows) if (it.desc, it.cmd, it.submenu) == (was.desc, was.cmd, was.submenu)), None)
                n = n if n is not None else index if index < len(col.rows) else None  # a Pause row that became Play stays put
                if n is not None:
                    col.list.select_row(col.list.get_row_at_index(n))
        GLib.idle_add(self.layout)  # once the new rows are allocated: a flyout sits beside its row
        return False

    @staticmethod
    def draw_hint(entry, cr) -> bool:
        if not entry.get_text():
            color = entry.get_style_context().get_color(Gtk.StateFlags.NORMAL)
            cr.set_source_rgba(color.red, color.green, color.blue, 0.45)
            cr.move_to(*entry.get_layout_offsets())
            PangoCairo.show_layout(cr, entry.create_pango_layout("Search"))
        return False

    def _layer_shell(self) -> None:
        GtkLayerShell.init_for_window(self)
        GtkLayerShell.set_layer(self, GtkLayerShell.Layer.OVERLAY)
        GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.ON_DEMAND)
        mx, my = num(self.cfg, "menu_margin_x"), num(self.cfg, "menu_margin_y")
        h, v = self.cfg["menu_halign"], self.cfg["menu_valign"]
        if self.at:
            x, y, mon = self.at
            GtkLayerShell.set_monitor(self, mon)
            GtkLayerShell.set_exclusive_zone(self, -1)  # margins count from the output edge, like the probe's coordinates
            width = mon.get_geometry().width
            w = self.col_width(self.tag0)
            height = mon.get_geometry().height
            # the menu height is not known before mapping: in the lower half grow upwards from the pointer
            v, my = ("bottom", height - y) if y > height // 2 else ("top", y)
            if x + 3 * w > width and x >= 2 * w:  # no room for two flyouts on the right: open leftwards
                h, mx = "right", max(0, width - x - w)
            else:
                h, mx = "left", x
        side = self.cfg.get("menu_side")
        full = self.full_side
        if side:
            # along the screen edge, below the bar; flyouts open towards the middle. Full height, or as tall as the list at the top or bottom
            h, mx = side, 0
            v = "top" if full else self.cfg["panel_height"]
        if h == "center":
            # the window grows with each flyout; a fixed left edge keeps the first column in place
            mon = self.mon or Gdk.Display.get_default().get_primary_monitor() or Gdk.Display.get_default().get_monitor(0)
            if self.mon:  # Wayland has no primary monitor: monitor 0 can be another output than the one in use
                GtkLayerShell.set_monitor(self, mon)
            h, mx = "left", (mon.get_geometry().width - self.col_width(self.tag0)) // 2
        self.halign, self.valign = h, v
        mon = self.at[2] if self.at else self.mon or Gdk.Display.get_default().get_primary_monitor() or Gdk.Display.get_default().get_monitor(0)
        self.margin_x, self.room_x = mx, mon.get_geometry().width - mx
        for edge, on, margin in (
            (GtkLayerShell.Edge.LEFT, h == "left", mx), (GtkLayerShell.Edge.RIGHT, h == "right", mx),
            (GtkLayerShell.Edge.TOP, v == "top", my), (GtkLayerShell.Edge.BOTTOM, v == "bottom" or full, 0 if side else my),
        ):
            GtkLayerShell.set_anchor(self, edge, on)
            GtkLayerShell.set_margin(self, edge, margin)

    def _max_height(self) -> int:
        room = self._room()
        cap = num(self.cfg, "menu_max_height") if "menu_max_height" in self.cfg else 0
        return min(room, cap) if cap else room

    def _room(self) -> int:
        if self.at:  # only the room on the side the menu grows to
            _x, y, mon = self.at
            return (y if self.valign == "bottom" else mon.get_geometry().height - y) - 4
        display = Gdk.Display.get_default()
        mon = self.mon or display.get_primary_monitor() or display.get_monitor(0)
        return mon.get_geometry().height - 2 * num(self.cfg, "menu_margin_y") - 60

    def items(self, tag: str) -> list[Item]:
        out = list(self.menus.get(tag, []))
        res = []
        for it in out:
            if it.pipe:
                it = Item(desc=it.desc, icon=it.icon, submenu="pipe:" + it.pipe)
            res.append(it)
        return res

    def load(self, tag: str) -> None:
        """A ^pipe() runs when its flyout opens, not when its parent is listed (a list can hold hundreds)."""
        if tag.startswith("pipe:") and tag not in self.menus:
            self.menus[tag] = run_pipe(tag[5:])

    def text_width(self, text: str, family: str, size: str, bold: bool) -> int:
        fd = Pango.FontDescription()
        fd.set_family(family)
        fd.set_absolute_size(int(size) * Pango.SCALE)
        if bold:
            fd.set_weight(Pango.Weight.BOLD)
        layout = self.create_pango_layout(text)
        layout.set_font_description(fd)
        return layout.get_pixel_size()[0]

    def col_width(self, tag: str) -> int:
        """menu_width, or wider when a title or item of this list does not fit; at most MAX_GROW."""
        base = num(self.cfg, "menu_width")
        if tag.startswith("pipe:"):
            self.load(tag)
        if self.cfg.get("grow") == "false" or (self.cfg.get("menu_side") and tag == self.tag0):
            return base
        parts = self.cfg["font"].replace("px", "").rsplit(" ", 1)
        family, size = (parts[0], parts[1]) if len(parts) == 2 and parts[1].isdigit() else ("Sans", "12")
        tfam, tsize = self.cfg.get("title_font") or family, self.cfg.get("title_size") or size
        icon = num(self.cfg, "icon_size")
        chrome = num(self.cfg, "menu_padding_left") + num(self.cfg, "menu_padding_right") + 2 * (num(self.cfg, "item_padding_x") + num(self.cfg, "menu_border")) + 12
        need = thumb = 0
        plain = False  # a row that is not a title, a banner or a thumbnail
        title = bool(self.cfg.get("title_font") or self.cfg.get("title_size"))  # theme.css styles titles only then
        for it in self.items(tag):
            if it.kind == "back" or (tag == self.tag0 and self.is_header(it)):
                continue
            if it.kind == "sep":
                need = max(need, self.text_width(it.desc, tfam, tsize, title) + chrome)
                continue
            tw = self.thumb_width(it) if self.is_thumb(it) else 0
            if tw:
                # little slack: the image fills the row
                thumb = max(thumb, tw + chrome - 6 + (20 if it.submenu else 0))
            elif self.is_static(it):
                plain = True  # banners are scaled to menu_width
            elif it.desc:  # also a thumbnail whose image is missing: it shows its name
                plain = True
                on, desc = switch_state(it)
                extra = (icon + 8 if icon else 0) + (20 if it.submenu and on is None else 0) + (0 if on is None else 74)
                need = max(need, self.text_width(label_text(desc), family, size, False) + extra + chrome)
        if thumb and not plain:  # a list of thumbnails is as wide as its widest image
            return min(max(need, thumb), max(base, MAX_GROW))
        return min(max(base, need, thumb), max(base, MAX_GROW))

    def add_column(self, tag: str) -> Column:
        self.load(tag)
        col = Column(tag, self.col_width(tag))
        ci = len(self.cols)
        col.list.connect("row-activated", lambda _l, row: self.on_activate(ci, row.get_index(), True))
        col.events.connect("motion-notify-event", lambda _w, ev, ci=ci: self.on_motion(ci, ev))
        self.cols.append(col)
        self.fixed.put(col.box, 0, 0)
        self.fill(col)
        col.box.show_all()
        return col

    def fill(self, col: Column) -> None:
        for child in col.list.get_children():
            col.list.remove(child)
        query = self.entry.get_text().strip().lower() if col is self.cols[0] else ""
        if query:
            for it in self.menus.get(col.tag, []):
                if it.pipe:  # searchable like a listed menu: run the pipes of the first column, not nested ones
                    self.load("pipe:" + it.pipe)
            pins = [i for i in self.menus.get(col.tag, []) if re.search(r"\bpin=1\b", i.meta)]  # pin=1 stays listed while searching
            rows = self.search_rows(query) + search_rows_grouped(self.menus, query, self.searches, self.tag0, pins) + pins
        else:
            # top=1: a title for the window that opens on this tag, not for its flyout
            rows = [i for i in self.items(col.tag) if i.kind != "back" and not (self.is_header(i) and (col.tag == self.tag0 or re.search(r"\btop=1\b", i.meta)))]
        col.rows = rows
        col.hover = None
        for it in rows:
            col.list.add(self._row(it, col.width))
        col.list.show_all()
        col.scroll.set_min_content_height(min(col.list.get_preferred_height()[1], self._max_height()))
        self.select_first(col)

    def _search_job(self, tag: str) -> None:
        GLib.idle_add(self._search_done, tag, run_pipe(tag[5:], SEARCH_TIMEOUT) or [Item(desc="No results")])

    def _search_done(self, tag: str, items: list[Item]) -> bool:
        if tag in self.searches:  # not dropped by a newer query
            self.menus[tag] = items
            for col in self.cols:
                if col.tag == tag:
                    col.width = self.col_width(tag)  # sized for the titles, not for "Searching…"
                    col.box.set_size_request(col.width, -1)
                    self.fill(col)
            self.layout()
        return False

    def search_rows(self, query: str) -> list[Item]:
        """One row per ^search() item: it opens the output of its command run with the typed text as $1."""
        rows, seen = [], set()
        for tag, items in self.menus.items():
            for it in items:
                if tag not in self.searches and it.search and it.search not in seen:
                    seen.add(it.search)
                    rows.append(Item(desc=f"{it.desc}: {GLib.markup_escape_text(query) if label_text(it.desc) != it.desc else query}", icon=it.icon, search=it.search))
        return rows

    @staticmethod
    def select_first(col: Column) -> None:
        for skip_heads in (True, False):  # Enter on a search keeps running the first hit, not opening its section
            for i, it in enumerate(col.rows):
                if not MenuWindow.is_static(it) and not (skip_heads and (is_sechead(it) or MenuWindow.is_back(it))):
                    col.list.select_row(col.list.get_row_at_index(i))
                    return

    def close_after(self, ci: int) -> None:
        if self.close_timer:
            GLib.source_remove(self.close_timer)
            self.close_timer = 0
        for col in self.cols[ci + 1:]:
            col.box.destroy()
        del self.cols[ci + 1:]
        self.cols[ci].open = None
        self.cols[ci].hover = None
        self.active = min(self.active, ci)

    def open_sub(self, ci: int, i: int, focus: bool) -> None:
        col = self.cols[ci]
        it = col.rows[i]
        if col.open == i and len(self.cols) > ci + 1:
            sub = self.cols[ci + 1]
        else:
            self.close_after(ci)
            self.load(it.submenu)
            if not any(x.kind != "back" for x in self.menus.get(it.submenu, [])):
                self.layout()
                return
            col.open = i
            sub = self.add_column(it.submenu)
            if focus:
                self.active = ci + 1
        if focus:
            self.active = ci + 1
            self.select_first(sub)
        self.layout()

    def row_y(self, col: Column) -> int:
        row = col.list.get_row_at_index(col.open) if col.open is not None else None
        pos = row.translate_coordinates(col.box, 0, 0) if row else None
        return pos[1] if pos else 0

    def add_back(self, col: Column) -> None:
        """A column that stands alone needs a way up."""
        it = Item(desc="<<< back", icon="go-previous")
        col.rows.insert(0, it)
        row = self._row(it, col.width)
        col.list.insert(row, 0)
        row.show_all()
        col.scroll.set_min_content_height(min(col.list.get_preferred_height()[1], self._max_height()))

    def layout(self) -> None:
        n = len(self.cols)
        ws = [c.width for c in self.cols]
        hs = [c.box.get_preferred_height()[1] for c in self.cols]
        if self.full_side:
            hs[0] = max(hs[0], self.cols[0].box.get_size_request()[1])  # set by fill_side to the surface height
        maxh = self._max_height()
        if self.valign == "bottom":
            # constant height, like center: a surface that grows upward moves other rows under a still pointer
            total = max(maxh, *hs)
            y0 = total - hs[0]
        elif self.valign == "center":
            # a surface of constant height keeps the compositor from re-centering (and the menu from jumping) when a taller flyout opens
            total = maxh
            y0 = (maxh - hs[0]) // 2
        else:
            total, y0 = max(maxh, hs[0]), 0
        win = self.get_window()
        if win and self.get_mapped() and not (self.at or self.mon):  # the compositor chose the output
            self.room_x = win.get_display().get_monitor_at_window(win).get_geometry().width - self.margin_x
        in_place = self.cfg.get("in_place") == "true"
        if in_place:  # every level starts where the first one is
            offs, ys = [0] * n, [max(0, min(y0, total - h)) for h in hs]
        else:
            rows = [self.row_y(c) for c in self.cols]
            offs, ys = place_columns(ws, hs, rows, self.room_x, total, y0, self.valign == "bottom")
        self.far = None if in_place else far_column(offs, ws)
        if self.valign not in ("bottom", "center"):
            total = max(y + h for y, h in zip(ys, hs))
        width = max(o + w for o, w in zip(offs, ws))
        if self.valign in ("bottom", "center"):
            self.fixed.set_size_request(width, total)
        region = cairo.Region()
        xs = [width - o - w if self.halign == "right" else o for o, w in zip(offs, ws)]
        hidden = set(range(n - 1)) if in_place else set()
        if hidden and not any(self.is_back(it) for it in self.cols[-1].rows):
            self.add_back(self.cols[-1])
            self.layout()
            return
        for i, col in enumerate(self.cols):
            self.fixed.move(col.box, xs[i], ys[i])
            col.box.set_opacity(0 if i in hidden else 1)  # not hide(): the next column is placed by its rows
            if i not in hidden:
                region.union(cairo.RectangleInt(xs[i], ys[i], ws[i], hs[i]))
        self.resize(1, 1)
        if win:
            win.input_shape_combine_region(region, 0, 0)

    def fill_side(self, _w, alloc) -> None:
        """The panel column takes the height the compositor gave the surface."""
        box = self.cols[0].box
        if box.get_size_request()[1] != alloc.height:
            box.set_size_request(num(self.cfg, "menu_width"), alloc.height)
            self.layout()

    def on_search(self, *_) -> None:
        for tag in self.searches:
            self.menus.pop(tag, None)
        self.searches.clear()
        self.close_after(0)
        self.active = 0
        self.fill(self.cols[0])
        self.layout()

    def on_motion(self, ci: int, ev) -> bool:
        if ci >= len(self.cols):
            return False
        if self.close_timer and ci != self.close_ci:  # moving inside the column that is closing its flyout must not keep it open
            GLib.source_remove(self.close_timer)
            self.close_timer = 0
        self.active = ci
        col = self.cols[ci]
        row = col.list.get_row_at_y(int(ev.y))
        if row is not None and row.get_index() != col.hover:
            col.hover = row.get_index()
            self.on_hover(ci, row.get_index())
        return False

    def _close_flyout(self, ci: int) -> bool:
        self.close_timer = 0
        if ci < len(self.cols) and self.cols[ci].open is not None:
            self.close_after(ci)
            self.layout()
        return False

    @staticmethod
    def is_back(it: Item) -> bool:
        return it.desc.startswith("<<<")

    def on_hover(self, ci: int, i: int) -> None:
        if ci >= len(self.cols):
            return
        if self.far is not None and ci < self.far:
            return  # on the way to the far column: only a click changes these
        col = self.cols[ci]
        self.active = ci
        row = col.list.get_row_at_index(i)
        if row.get_selectable() and col.list.get_selected_row() is not row:
            col.list.select_row(row)
        if col.rows[i].submenu and self.cfg.get("in_place") != "true":  # in place, a hover would replace the list under the pointer
            if self.close_timer:
                GLib.source_remove(self.close_timer)
                self.close_timer = 0
            self.open_sub(ci, i, focus=False)
        elif col.open is not None:
            # grace period: the pointer may cross this row on its way to the flyout
            if self.close_timer:
                GLib.source_remove(self.close_timer)
            self.close_ci = ci
            self.close_timer = GLib.timeout_add(250, self._close_flyout, ci)

    @staticmethod
    def is_header(it: Item) -> bool:
        return bool(re.search(r"\bheader=1\b", it.meta))

    @staticmethod
    def is_static(it: Item) -> bool:
        return it.kind == "sep" or bool(re.search(r"\b(banner|swatch)=|\btitle=1\b", it.meta))

    def _static_row(self, it: Item, col_width: int) -> Gtk.ListBoxRow:
        """Image banner (banner=1: icon is an image path) or color strip (swatch=#rrggbb,...), not selectable."""
        row = Gtk.ListBoxRow(selectable=False, activatable=False)
        row.get_style_context().add_class("banner")
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        # as wide as the selection bar of the rows below
        width = col_width - num(self.cfg, "menu_padding_left") - num(self.cfg, "menu_padding_right") - 2 * (num(self.cfg, "menu_border") + theme.ROW_MARGIN)
        m = re.search(r"\bswatch=([^\s]+)", it.meta)
        if m:
            strip = Gtk.Box(homogeneous=True)
            for color in m.group(1).split(","):
                rgba = Gdk.RGBA()
                rgba.parse(color)
                area = Gtk.DrawingArea()
                area.set_size_request(-1, 14)
                area.connect("draw", lambda w, cr, rgba=rgba: (cr.set_source_rgba(rgba.red, rgba.green, rgba.blue, 1), cr.paint(), False)[2])
                strip.pack_start(area, True, True, 0)
            box.pack_start(strip, False, False, 0)
        else:
            try:
                edge = num(self.cfg, "menu_border")
                pix = banner_pixbuf(it, max(1, width - 2 * edge))
                frame = Gtk.Box(halign=Gtk.Align.CENTER)
                frame.get_style_context().add_class("bannerframe")
                frame.pack_start(Gtk.Image.new_from_pixbuf(pix), False, False, 0)
                box.pack_start(frame, False, False, 0)
            except Exception:
                pass
            if it.desc:
                label = Gtk.Label(xalign=0, ellipsize=Pango.EllipsizeMode.END)
                label.set_markup(f"<b>{GLib.markup_escape_text(it.desc)}</b>")
                label.set_margin_start(num(self.cfg, "item_padding_x"))
                box.pack_start(label, False, False, 0)
        row.add(box)
        return row

    def _row(self, it: Item, col_width: int) -> Gtk.ListBoxRow:
        if self.is_header(it) and re.search(r"\btitle=1\b", it.meta):  # a submenu title, shown in a flyout
            row = Gtk.ListBoxRow(selectable=False, activatable=False)
            row.add(self.title_widget(it))
            return row
        if it.kind != "sep" and self.is_static(it):
            return self._static_row(it, col_width)
        row = Gtk.ListBoxRow()
        if it.kind == "sep":
            row.get_style_context().add_class("sep")
            row.set_selectable(False)
            row.set_activatable(False)
            box = Gtk.Box(spacing=6)
            align = self.cfg.get("sep_halign", "left") if it.desc else "left"

            def line():
                sep = Gtk.Separator(valign=Gtk.Align.CENTER)
                sep.get_style_context().add_class("sepline")
                box.pack_start(sep, True, True, 0)

            bar = bool(it.desc)  # a titled separator is a tinted bar; only a plain one draws a line
            if bar:
                row.get_style_context().add_class("bar")
            lines = bool(num(self.cfg, "sep_thickness")) and not bar  # the line fills what the title leaves
            if lines and align != "left":
                line()
            if it.desc:
                # without lines the title itself takes the row and moves
                title = Gtk.Label(xalign=0 if lines else {"left": 0, "center": 0.5, "right": 1}[align])
                set_label(title, it.desc)
                box.pack_start(title, not lines, not lines, 0)
            if lines and align != "right":
                line()
            row.add(box)
            return row
        box = Gtk.Box(spacing=8)
        size = num(self.cfg, "icon_size")
        m = re.search(r"\bsize=(\d+)", it.meta)
        if m:
            size = int(m.group(1))
        solar_logo = ""
        if it.icon == "mbwl-mus" and self.cfg.get("menu_icons") == "solar" and Gtk.Settings.get_default().get_property("gtk-icon-theme-name") == "BeautySolar":
            data = os.environ.get("XDG_DATA_HOME", os.path.expanduser("~/.local/share"))
            solar_logo = os.path.join(data, "musbox", "logo-solar.svg")  # written by mbwl-colors
        if solar_logo and os.path.isfile(solar_logo) and size:
            icon = self._icon(solar_logo, size)
        elif it.icon in glyphs.DRAWN and size:
            icon = self._drawn(it.icon, size)
        elif self.glyph_font and it.icon and size and not os.path.isabs(it.icon):
            # a name without a glyph leaves an empty slot: only the start menu (or menu_icons=solar) shows theme images
            if it.icon == "text-x-generic":  # a plain entry gets a dot, icons stay for sections
                icon = self._glyph("\u2022", size, "dot")
            else:
                icon = self._glyph(glyphs.GLYPHS[it.icon], size, "glyph") if it.icon in glyphs.GLYPHS else None
        elif self.cfg.get("menu_icons") == "solar" and it.icon == "text-x-generic" and size:
            icon = self._glyph("\u2022", size, "dot", "sans")
        else:
            icon = self._icon(self._theme_name(it.icon), size) if it.icon and size else None
        if size:  # icon_size 0 leaves no room for icons; thumbnails with their own size= stay
            box.pack_start(icon or Gtk.Box(), False, False, 0)
            if icon is None:
                box.get_children()[0].set_size_request(size, size)
        on, desc = switch_state(it)
        if self.is_thumb(it) and icon is not None:
            row.set_tooltip_text(label_text(it.desc))  # the name is still searchable
        else:
            label = Gtk.Label(xalign=0, ellipsize=Pango.EllipsizeMode.END, max_width_chars=40)
            set_label(label, desc)
            box.pack_start(label, True, True, 0)
        if on is not None:  # drawn, not a Gtk.Switch: the row takes the click and the colors stay the menu's
            switch = Gtk.Box(valign=Gtk.Align.CENTER)
            switch.get_style_context().add_class("switch")
            knob = Gtk.Box()
            knob.get_style_context().add_class("knob")
            if on:
                switch.get_style_context().add_class("on")
                switch.pack_end(knob, False, False, 0)
            else:
                switch.pack_start(knob, False, False, 0)
        if on is not None or it.submenu:
            arrow = Gtk.Label(label="▸")
            arrow.set_opacity(1 if it.submenu else 0)  # an empty slot keeps the switches in one column
            box.pack_end(arrow, False, False, 0)
        if on is not None:
            if it.submenu and it.workdir and "toggle=1" in it.meta:  # the row opens the options, the switch has its own command
                target = Gtk.EventBox(visible_window=False)
                target.add(switch)
                target.connect("button-press-event", lambda *_: True)  # not a click on the row
                target.connect("button-release-event", self.on_switch, it)
                box.pack_end(target, False, False, 0)
            else:
                box.pack_end(switch, False, False, 0)
        if re.search(r"\bbutton=1\b", it.meta):  # a main action: framed, icon and label centered
            row.get_style_context().add_class("button")
            box.set_halign(Gtk.Align.CENTER)
        row.add(box)
        return row

    @staticmethod
    def thumb_width(it: Item) -> int:
        """Width of the thumbnail as _icon draws it: scaled to fit size x size."""
        size = int(re.search(r"\bsize=(\d+)", it.meta).group(1))
        key = (it.icon, size)
        if key not in THUMB_WIDTHS:  # col_width runs on every flyout open
            info = GdkPixbuf.Pixbuf.get_file_info(it.icon)
            ok = info[0] is not None and info[1] > 0 and info[2] > 0
            THUMB_WIDTHS[key] = round(info[1] * min(size / info[1], size / info[2])) if ok else 0  # 0: the image does not load
        return THUMB_WIDTHS[key]

    @staticmethod
    def is_thumb(it: Item) -> bool:
        """An image file with its own size= is a thumbnail: the row shows the image only."""
        return os.path.isabs(it.icon) and bool(re.search(r"\bsize=[1-9]\d*", it.meta))

    @staticmethod
    def _glyph_font() -> str:
        """The installed Symbols Nerd Font family, or "" with a hint: without it the menus fall back to the icon theme."""
        families = {f.get_name() for f in PangoCairo.font_map_get_default().list_families()}
        font = next((f for f in glyphs.FONTS if f in families), "")
        if not font:
            print("mbwl-menu: glyph icons need ttf-nerd-fonts-symbols; showing the icon theme", file=sys.stderr)
        return font

    @staticmethod
    def _theme_name(name: str) -> str:
        """The name itself or a stand-in, preferring icons of the chosen theme over inherited ones."""
        alts = glyphs.THEME_FALLBACK.get(name)
        if not alts:
            return name
        theme = Gtk.Settings.get_default().get_property("gtk-icon-theme-name") or ""
        parts = theme.split("-")  # Numix-Circle-Light inherits from Numix-Circle and Numix
        own = [f"/{'-'.join(parts[:i])}/" for i in range(1, len(parts) + 1)]
        found = []
        for n in (name, *alts):
            info = Gtk.IconTheme.get_default().lookup_icon(n, 24, 0)
            if info:
                if any(p in (info.get_filename() or "") for p in own):
                    return n
                found.append(n)
        return found[0] if found else name

    def _glyph(self, glyph: str, size: int, css: str = "", family: str = "") -> Gtk.Label:
        """A glyph in the menu text color. Pango sizes are in 1/1024 pt: px at the screen dpi, a bit smaller to sit in the icon box."""
        dpi = Gdk.Screen.get_default().get_resolution()
        pt = size * 72 / (dpi if dpi > 0 else 96)
        label = Gtk.Label()
        label.set_markup(f'<span font_family="{family or self.glyph_font}" size="{int(pt * 0.85 * 1024)}">{glyph}</span>')
        label.set_size_request(size, size)
        if css:
            label.get_style_context().add_class(css)
        return label

    @staticmethod
    def _drawn(name: str, size: int) -> Gtk.Image:
        """An icon the font lacks; GTK recolors a -symbolic file with the text color."""
        path = os.path.join(os.path.dirname(__file__), "icons", name + "-symbolic.svg")
        image = Gtk.Image.new_from_gicon(Gio.FileIcon.new(Gio.File.new_for_path(path)), Gtk.IconSize.MENU)
        image.set_pixel_size(round(size * 0.9))
        image.set_size_request(size, size)
        image.get_style_context().add_class("glyph")
        return image

    @staticmethod
    def _icon(name: str, size: int) -> Gtk.Image | None:
        if os.path.isabs(name):
            try:
                key = (name, size)
                if len(PIXBUFS) > 400:
                    PIXBUFS.clear()
                if key not in PIXBUFS:  # a flyout is rebuilt on every hover; decoding 60 thumbnails each time made it lag
                    PIXBUFS[key] = GdkPixbuf.Pixbuf.new_from_file_at_size(name, size, size)
                return Gtk.Image.new_from_pixbuf(PIXBUFS[key])
            except Exception:
                return None
        img = Gtk.Image.new_from_icon_name(name, Gtk.IconSize.MENU)
        img.set_pixel_size(size)
        return img

    def on_activate(self, ci: int, i: int, click: bool = False) -> None:
        it = self.cols[ci].rows[i]
        if ci and self.is_back(it):  # the parent is still open: no need to run the menu again
            self.close_after(ci - 1)
            self.layout()
            return
        if it.search:  # runs on activation only: a hover must not start an online search
            text = self.entry.get_text().strip()
            if not text:
                self.entry.grab_focus()
                return
            tag = "pipe:set -- " + shlex.quote(text) + "; " + it.search
            if tag not in self.menus:  # results stay until the text changes
                self.searches.add(tag)
                self.menus[tag] = [Item(desc="Searching…")]
                threading.Thread(target=self._search_job, args=(tag,), daemon=True).start()
            it.submenu = tag
        if it.submenu:
            col = self.cols[ci]
            if click and col.open == i and len(self.cols) > ci + 1:
                self.close_after(ci)
                self.layout()
            else:
                self.open_sub(ci, i, focus=True)
        elif it.cmd:
            self.run(it)
            if re.search(r"\brefresh=1\b", it.meta):  # refresh=1 also builds the menu again from its command
                self.schedule_refresh()
            if not re.search(r"\bkeep=1\b", it.meta):  # keep=1 leaves the menu open for the next action
                self.close_menu()

    def flip(self, it: Item) -> None:
        """Run the toggle command of a switch on a submenu row; it sits in the workdir field."""
        self.run(Item(cmd=it.workdir))
        self.close_menu()

    def on_switch(self, _w, ev, it: Item) -> bool:
        if ev.button == 1:
            self.flip(it)
        return True

    def close_level(self) -> bool:
        """Close the active flyout, or clear the search; False when nothing is left to close."""
        if self.active > 0:
            self.close_after(self.active - 1)
            self.layout()
            return True
        if len(self.cols) > 1:
            self.close_after(0)
            self.layout()
            return True
        if self.entry.get_text():
            self.entry.set_text("")
            return True
        return False

    def run(self, it: Item) -> None:
        cmd = it.cmd
        if it.term:
            cmd = f"{self.cfg['terminal_exec']} {self.cfg['terminal_args']} {cmd}"
        env = dict(os.environ)
        if self.cfg.get("menu_side") and cmd.lstrip().startswith("mbwl-settings"):
            env["MBWL_SIDE"] = self.cfg["menu_side"]  # the settings panel reopens as a panel
        subprocess.Popen(["sh", "-c", cmd], cwd=os.path.expanduser(it.workdir) or None, env=env,
                         start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def move(self, step: int) -> None:
        col = self.cols[self.active]
        sel = col.list.get_selected_row()
        i = sel.get_index() if sel else -1
        while True:
            i += step
            row = col.list.get_row_at_index(i)
            if row is None:
                return
            if row.get_selectable():
                col.list.select_row(row)
                self.reveal(col, row)
                if col.open is not None:
                    self.close_after(self.active)
                    self.layout()
                return

    @staticmethod
    def reveal(col: Column, row) -> None:
        """select_row does not scroll, and the keyboard focus stays in the search entry: bring the row into view."""
        adj = col.scroll.get_vadjustment()
        alloc = row.get_allocation()
        if alloc.width <= 1:
            return  # not allocated yet
        first = all(not col.list.get_row_at_index(j).get_selectable() for j in range(row.get_index()))
        if first:
            adj.set_value(adj.get_lower())  # the titles above the first row come along
        elif alloc.y < adj.get_value():
            adj.set_value(alloc.y)
        elif alloc.y + alloc.height > adj.get_value() + adj.get_page_size():
            adj.set_value(alloc.y + alloc.height - adj.get_page_size())

    def on_key(self, _w, ev) -> bool:
        key = Gdk.keyval_name(ev.keyval)
        col = self.cols[self.active]
        sel = col.list.get_selected_row()
        if key in ("Down", "Up"):
            self.move(1 if key == "Down" else -1)
        elif key == "Escape":
            if not self.close_level():
                self.close_menu()
        elif key == "space" and sel and not self.entry.get_text() and switch_state(col.rows[sel.get_index()])[0] is not None:
            it = col.rows[sel.get_index()]
            if it.submenu and "toggle=1" in it.meta:
                self.flip(it)
            else:
                self.on_activate(self.active, sel.get_index())
        elif key in ("Return", "KP_Enter") and sel:
            self.on_activate(self.active, sel.get_index())
        elif key == "Right" and sel and col.rows[sel.get_index()].submenu:
            self.on_activate(self.active, sel.get_index())
        elif key == "Left" and len(self.cols) == 1:
            return False  # moves the cursor in the search entry
        elif key == "Left" or (key == "BackSpace" and not self.entry.get_text()):
            self.close_level()
        else:
            return False
        return True

    def close_menu(self) -> None:
        self.destroy()


def run(menus, cfg, tag=ROOT, at_pointer=False, reload=None) -> None:
    # a centered menu opens on the output under the pointer
    found = locate_pointer() if at_pointer or (cfg["menu_halign"] == "center" and not cfg.get("menu_side")) else None
    MenuWindow(menus, cfg, tag, found if at_pointer else None, reload, found[2] if found else None)
    Gtk.main()
