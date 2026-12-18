import os
import re
import subprocess

import gi

gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
gi.require_version("Gtk", "3.0")
gi.require_version("Pango", "1.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gdk, GdkPixbuf, Gtk, GtkLayerShell, Pango  # noqa: E402

from . import theme  # noqa: E402
from .config import num  # noqa: E402
from .csvparse import ROOT, Item, run_pipe  # noqa: E402


class MenuWindow(Gtk.Window):
    def __init__(self, menus: dict[str, list[Item]], cfg: dict[str, str], tag: str = ROOT):
        super().__init__()
        self.menus, self.cfg = menus, cfg
        self.trail = [ROOT, tag] if tag != ROOT else [ROOT]
        self.pipes: dict[str, list[Item]] = {}
        self.rows: list[Item] = []

        prov = Gtk.CssProvider()
        prov.load_from_data(theme.css(cfg).encode())
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov, Gtk.STYLE_PROVIDER_PRIORITY_USER)

        self._layer_shell()
        self.set_app_paintable(True)
        self.set_visual(self.get_screen().get_rgba_visual())

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.set_name("menu")
        self.entry = Gtk.Entry(placeholder_text="Type to search")
        self.entry.connect("changed", lambda *_: self.show_tag())
        self.list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.SINGLE)
        self.list.connect("row-activated", self.on_activate)
        self.scroll = scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
        scroll.add(self.list)
        box.pack_start(self.entry, False, False, 2)
        box.pack_start(scroll, True, True, 0)
        self.add(box)
        self.set_size_request(num(cfg, "menu_width"), -1)

        self.connect("key-press-event", self.on_key)
        self.connect("focus-out-event", lambda *_: self.close_menu())
        self.connect("destroy", Gtk.main_quit)
        self.show_tag()
        self.show_all()

    def _layer_shell(self) -> None:
        GtkLayerShell.init_for_window(self)
        GtkLayerShell.set_layer(self, GtkLayerShell.Layer.OVERLAY)
        GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.ON_DEMAND)
        mx, my = num(self.cfg, "menu_margin_x"), num(self.cfg, "menu_margin_y")
        h, v = self.cfg["menu_halign"], self.cfg["menu_valign"]
        for edge, on, margin in (
            (GtkLayerShell.Edge.LEFT, h == "left", mx), (GtkLayerShell.Edge.RIGHT, h == "right", mx),
            (GtkLayerShell.Edge.TOP, v == "top", my), (GtkLayerShell.Edge.BOTTOM, v == "bottom", my),
        ):
            GtkLayerShell.set_anchor(self, edge, on)
            GtkLayerShell.set_margin(self, edge, margin)

    def _max_height(self) -> int:
        display = Gdk.Display.get_default()
        mon = display.get_primary_monitor() or display.get_monitor(0)
        return mon.get_geometry().height - 2 * num(self.cfg, "menu_margin_y") - 60

    def items(self, tag: str) -> list[Item]:
        out = list(self.menus.get(tag, []))
        res = []
        for it in out:
            if it.pipe:
                key = it.pipe
                if key not in self.pipes:
                    self.pipes[key] = run_pipe(key)
                it = Item(desc=it.desc, icon=it.icon, submenu="pipe:" + key)
                self.menus["pipe:" + key] = self.pipes[key]
            res.append(it)
        return res

    def show_tag(self) -> None:
        for child in self.list.get_children():
            self.list.remove(child)
        query = self.entry.get_text().strip().lower()
        if query:
            seen, rows = set(), []
            for tag in list(self.menus):
                for it in self.menus[tag]:
                    if it.kind == "item" and it.cmd and query in it.desc.lower() and (it.desc, it.cmd) not in seen:
                        seen.add((it.desc, it.cmd))
                        rows.append(it)
        else:
            rows = self.items(self.trail[-1])
            if len(self.trail) > 1 and not any(i.kind == "back" for i in rows):
                rows = [Item(kind="back", desc="Back")] + rows
        self.rows = rows
        for it in rows:
            self.list.add(self._row(it))
        self.list.show_all()
        self.scroll.set_min_content_height(min(self.list.get_preferred_height()[1], self._max_height()))
        for i, it in enumerate(rows):
            if it.kind not in ("sep",):
                self.list.select_row(self.list.get_row_at_index(i))
                break

    def _row(self, it: Item) -> Gtk.ListBoxRow:
        row = Gtk.ListBoxRow()
        if it.kind == "sep":
            row.get_style_context().add_class("sep")
            row.set_selectable(False)
            row.set_activatable(False)
            row.add(Gtk.Label(label=it.desc, xalign=0))
            return row
        box = Gtk.Box(spacing=8)
        size = num(self.cfg, "icon_size")
        m = re.search(r"\bsize=(\d+)", it.meta)
        if m:
            size = int(m.group(1))
        icon = self._icon(it.icon, size) if it.icon else None
        box.pack_start(icon or Gtk.Box(), False, False, 0)
        if icon is None:
            box.get_children()[0].set_size_request(size, size)
        label = Gtk.Label(label=it.desc, xalign=0, ellipsize=Pango.EllipsizeMode.END, max_width_chars=40)
        box.pack_start(label, True, True, 0)
        if it.submenu:
            box.pack_end(Gtk.Label(label="▸"), False, False, 0)
        row.add(box)
        return row

    @staticmethod
    def _icon(name: str, size: int) -> Gtk.Image | None:
        if os.path.isabs(name):
            try:
                return Gtk.Image.new_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_size(name, size, size))
            except Exception:
                return None
        img = Gtk.Image.new_from_icon_name(name, Gtk.IconSize.MENU)
        img.set_pixel_size(size)
        return img

    def on_activate(self, _list, row) -> None:
        it = self.rows[row.get_index()]
        if it.kind == "back":
            self.go_back()
        elif it.submenu:
            self.trail.append(it.submenu)
            self.entry.set_text("")
            self.show_tag()
        elif it.cmd:
            self.run(it)
            self.close_menu()

    def go_back(self) -> bool:
        if self.entry.get_text():
            self.entry.set_text("")
            return True
        if len(self.trail) > 1:
            self.trail.pop()
            self.show_tag()
            return True
        return False

    def run(self, it: Item) -> None:
        cmd = it.cmd
        if it.term:
            cmd = f"{self.cfg['terminal_exec']} {self.cfg['terminal_args']} {cmd}"
        subprocess.Popen(["sh", "-c", cmd], cwd=os.path.expanduser(it.workdir) or None,
                         start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def move(self, step: int) -> None:
        sel = self.list.get_selected_row()
        i = sel.get_index() if sel else -1
        while True:
            i += step
            row = self.list.get_row_at_index(i)
            if row is None:
                return
            if row.get_selectable():
                self.list.select_row(row)
                return

    def on_key(self, _w, ev) -> bool:
        key = Gdk.keyval_name(ev.keyval)
        if key in ("Down", "Up"):
            self.move(1 if key == "Down" else -1)
        elif key == "Escape":
            if not self.go_back():
                self.close_menu()
        elif key in ("Return", "KP_Enter", "Right") and self.list.get_selected_row():
            row = self.list.get_selected_row()
            if key != "Right" or self.rows[row.get_index()].submenu:
                self.on_activate(self.list, row)
        elif key == "Left" or (key == "BackSpace" and not self.entry.get_text()):
            self.go_back()
        else:
            return False
        return True

    def close_menu(self) -> None:
        self.destroy()


def run(menus, cfg, tag=ROOT) -> None:
    MenuWindow(menus, cfg, tag)
    Gtk.main()
