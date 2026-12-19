"""User settings of the mbwl tools: ~/.config/mabox-labwc-ce/mbwl.conf (INI, one section per tool).

A section falls back to the old per-tool file (bar.conf, wallpaper.conf) for keys mbwl.conf does not set.
"""
import configparser
import os

LEGACY = {"bar": "bar.conf", "wallpaper": "wallpaper.conf"}


def cfg_dir() -> str:
    return os.path.join(os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config")), "mabox-labwc-ce")


def _parser() -> configparser.ConfigParser:
    p = configparser.ConfigParser(delimiters=("=",), interpolation=None, strict=False)
    p.optionxform = str
    try:
        p.read(os.path.join(cfg_dir(), "mbwl.conf"), encoding="utf-8")
    except (configparser.Error, OSError, UnicodeDecodeError):
        return configparser.ConfigParser(delimiters=("=",), interpolation=None)  # a broken file must not stop a tool
    return p


def section(name: str) -> dict[str, str]:
    out: dict[str, str] = {}
    try:
        for line in open(os.path.join(cfg_dir(), LEGACY[name]), encoding="utf-8"):
            k, sep, v = line.partition("=")
            if sep and k.strip():
                out[k.strip()] = v.strip()
    except (KeyError, OSError, UnicodeDecodeError):
        pass
    p = _parser()
    if p.has_section(name):
        out.update(p[name])
    return out


def get(name: str, key: str, default: str) -> str:
    return section(name).get(key, default)


def save(name: str, values: dict[str, str]) -> None:
    """Replace one section, keep the others. Comments in the file are not kept."""
    p = _parser()
    p[name] = values
    os.makedirs(cfg_dir(), exist_ok=True)
    with open(os.path.join(cfg_dir(), "mbwl.conf"), "w", encoding="utf-8") as fh:
        p.write(fh)
