"""Bar presets: named sets of the [bar] keys of mbwl.conf.

A preset is ~/.config/mabox-labwc-ce/bar-presets/NAME.conf (key=value), with an optional NAME.launchers.csv
and a preview NAME.png. Built-in presets ship in the config dir of the package and are read from there;
they cannot be renamed, deleted or overwritten.
"""
import os
import re
import shutil

import mbwl_conf

NAME = re.compile(r"[\w. -]{1,40}")
SKIP = ("output",)  # monitor specific
SHIPPED = ["/usr/share/mabox-labwc-ce/config/bar-presets", os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "..", "configs", "mabox-labwc-ce", "bar-presets")]


class PresetError(Exception):
    pass


def user_dir() -> str:
    return os.path.join(mbwl_conf.cfg_dir(), "bar-presets")


def shipped_dir() -> str:
    return next((d for d in SHIPPED if os.path.isdir(d)), SHIPPED[0])


def check_name(name: str) -> str:
    if not NAME.fullmatch(name) or name.strip() != name:
        raise PresetError("a preset name has letters, digits, space, dot, dash or underscore (max 40)")
    return name


def _file(name: str, ext: str = ".conf") -> str:
    """The user's file when there is one, else the shipped file."""
    check_name(name)
    mine = os.path.join(user_dir(), name + ext)
    return mine if os.path.exists(mine) else os.path.join(shipped_dir(), name + ext)


def _names(d: str) -> set[str]:
    try:
        return {f[:-5] for f in os.listdir(d) if f.endswith(".conf") and NAME.fullmatch(f[:-5]) and f[:-5].strip() == f[:-5]}
    except OSError:
        return set()


def names() -> list[str]:
    return sorted(_names(user_dir()) | _names(shipped_dir()), key=str.lower)


def builtin(name: str) -> bool:
    """True while no saved preset hides the shipped one."""
    return name in _names(shipped_dir()) and name not in _names(user_dir())


def read(name: str) -> dict[str, str]:
    out = {}
    try:
        with open(_file(name), encoding="utf-8") as fh:
            for line in fh:
                k, sep, v = line.rstrip("\n").partition("=")
                if sep and k.strip() and not k.startswith("#"):
                    out[k.strip()] = v.strip()
    except (OSError, UnicodeDecodeError):
        raise PresetError(f"no preset named {name}") from None
    if not out:
        raise PresetError(f"no preset named {name}")
    return out


def save(name: str, cfg: dict[str, str], launchers: str = "") -> None:
    check_name(name)
    os.makedirs(user_dir(), exist_ok=True)
    path = os.path.join(user_dir(), name + ".conf")
    tmp = f"{path}.{os.getpid()}.tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write("".join(f"{k}={v}\n" for k, v in cfg.items() if k not in SKIP))
    os.replace(tmp, path)
    mine = os.path.join(user_dir(), name + ".launchers.csv")
    if launchers and os.path.isfile(launchers):
        shutil.copyfile(launchers, mine)
    elif os.path.exists(mine):
        os.remove(mine)


def launchers(name: str) -> str:
    """Path of the launcher list saved with the preset, or empty."""
    p = _file(name, ".launchers.csv")
    return p if os.path.isfile(p) else ""


def png(name: str) -> str:
    return os.path.join(user_dir(), check_name(name) + ".png")


def rename(old: str, new: str) -> None:
    check_name(new)
    if builtin(old):
        raise PresetError(f"{old} is built in; save a copy under another name")
    read(old)
    if new in names():
        raise PresetError(f"{new} exists")
    for ext in (".conf", ".launchers.csv", ".png"):
        if os.path.exists(os.path.join(user_dir(), old + ext)):
            os.rename(os.path.join(user_dir(), old + ext), os.path.join(user_dir(), new + ext))


def delete(name: str) -> None:
    if builtin(name):
        raise PresetError(f"{name} is built in and cannot be deleted")
    read(name)
    for ext in (".conf", ".launchers.csv", ".png"):
        if os.path.exists(os.path.join(user_dir(), name + ext)):
            os.remove(os.path.join(user_dir(), name + ext))


def active(cfg: dict[str, str]) -> str:
    """The preset whose keys all equal the current settings (the first when several do), or empty."""
    for n in names():
        try:
            p = read(n)
        except PresetError:
            continue
        if all(cfg.get(k) == v for k, v in p.items() if k not in SKIP):
            return n
    return ""
