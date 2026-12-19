"""XDG .desktop files -> category submenus, merged into the menu tag `lx-apps`."""
import configparser
import locale
import os
import re

from .csvparse import Item

# menu name -> (icon, desktop categories that file under it)
CATEGORIES = [
    ("Accessories", "applications-accessories", {"Utility"}),
    ("Development", "applications-development", {"Development"}),
    ("Education", "applications-science", {"Education", "Science"}),
    ("Games", "applications-games", {"Game"}),
    ("Graphics", "applications-graphics", {"Graphics"}),
    ("Internet", "applications-internet", {"Network"}),
    ("Multimedia", "applications-multimedia", {"AudioVideo", "Audio", "Video"}),
    ("Office", "applications-office", {"Office"}),
    ("Settings", "preferences-desktop", {"Settings"}),
    ("System", "applications-system", {"System"}),
]
FIELD_CODES = re.compile(r"%[a-zA-Z%]")


def _dirs() -> list[str]:
    home = os.environ.get("XDG_DATA_HOME", os.path.expanduser("~/.local/share"))
    dirs = os.environ.get("XDG_DATA_DIRS", "/usr/local/share:/usr/share").split(":")
    return [os.path.join(d, "applications") for d in [home] + dirs]


def _name(entry, langs: list[str]) -> str:
    for lang in langs:
        if f"Name[{lang}]" in entry:
            return entry[f"Name[{lang}]"]
    return entry.get("Name", "")


def read_apps(desktop: str = "labwc") -> list[tuple[str, Item, set[str]]]:
    lang = (locale.getlocale()[0] or "").split(".")[0]
    langs = [x for x in (lang, lang.split("_")[0]) if x]
    seen, apps = set(), []
    for d in _dirs():
        if not os.path.isdir(d):
            continue
        for root, _dirs_, files in os.walk(d):
            for fn in files:
                if not fn.endswith(".desktop"):
                    continue
                ident = os.path.relpath(os.path.join(root, fn), d).replace("/", "-")
                if ident in seen:
                    continue
                seen.add(ident)
                cp = configparser.RawConfigParser(strict=False, interpolation=None)
                cp.optionxform = str
                try:
                    cp.read(os.path.join(root, fn), encoding="utf-8")
                    e = cp["Desktop Entry"]
                except (configparser.Error, KeyError, UnicodeDecodeError, OSError):
                    continue
                if e.get("Type") != "Application" or e.get("NoDisplay") == "true" or e.get("Hidden") == "true":
                    continue
                only = [x for x in e.get("OnlyShowIn", "").split(";") if x]
                if only and desktop not in only:
                    continue
                name, cmd = _name(e, langs), FIELD_CODES.sub("", e.get("Exec", "")).strip()
                if not name or not cmd:
                    continue
                item = Item(desc=name, cmd=cmd, icon=e.get("Icon", ""), term=e.get("Terminal") == "true",
                            workdir=e.get("Path", ""))
                apps.append((name, item, set(e.get("Categories", "").split(";"))))
    return sorted(apps, key=lambda a: a[0].lower())


def build(menus: dict[str, list[Item]], tag: str = "lx-apps") -> None:
    """Fill `tag` (and the category submenus it links to) from the installed apps."""
    apps = read_apps()
    menus.setdefault(tag, [])
    for title, icon, cats in CATEGORIES:
        items = [it for _n, it, c in apps if c & cats]
        if items:
            sub = f"{tag}-{title.lower()}"
            menus[sub] = items
            menus[tag].append(Item(desc=title, icon=icon, submenu=sub))
    menus[tag].sort(key=lambda i: i.desc.lower())


def inline(menus: dict[str, list[Item]], tag: str = "lx-apps") -> None:
    """Put the category items where the item that opens `tag` is, so the main menu lists them directly."""
    for name, items in menus.items():
        if name != tag and any(i.submenu == tag for i in items):
            menus[name] = [x for i in items for x in (menus.get(tag, []) if i.submenu == tag else [i])]
