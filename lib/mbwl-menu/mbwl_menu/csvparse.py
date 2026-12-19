"""jgmenu CSV parser: text -> {tag: [Item]}. The first tag is the root menu."""
import os
import re
import subprocess
import sys
from dataclasses import dataclass

ROOT = "root"
_MARKUP = re.compile(r"^\^(\w+)\((.*)\)$", re.S)


@dataclass
class Item:
    kind: str = "item"      # item | sep | back
    desc: str = ""
    cmd: str = ""
    icon: str = ""
    workdir: str = ""
    meta: str = ""
    submenu: str = ""       # tag to open for ^checkout()/^pipe()
    pipe: str = ""          # command whose output becomes the submenu
    term: bool = False      # run cmd in a terminal (^term())
    search: str = ""        # command that gets the typed text as $1 and prints the result menu (^search())


def split_fields(line: str) -> list[str]:
    """Split on commas outside triple quotes; a lone double quote is literal."""
    fields, buf, quoted, i = [], [], False, 0
    while i < len(line):
        if line.startswith('"""', i):
            quoted = not quoted
            i += 3
        elif line[i] == "," and not quoted and len(fields) < 4:
            fields.append("".join(buf))
            buf = []
            i += 1
        else:
            buf.append(line[i])
            i += 1
    fields.append("".join(buf))
    return [f.strip() for f in fields]


def _command(item: Item) -> None:
    m = _MARKUP.match(item.cmd)
    if not m:
        return
    name, arg = m.groups()
    if name == "checkout":
        item.submenu, item.cmd = arg, ""
    elif name == "pipe":
        item.pipe, item.cmd = arg, ""
    elif name == "search":
        item.search, item.cmd = arg, ""
    elif name == "term":
        item.term, item.cmd = True, arg


def parse(text: str, base: str = ".", warn=None, depth: int = 0) -> dict[str, list[Item]]:
    warn = warn or (lambda msg: print(f"mbwl-menu: {msg}", file=sys.stderr))
    menus: dict[str, list[Item]] = {ROOT: []}
    cur = ROOT
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("@"):
            warn(f"ignoring widget line: {line[:40]}")
            continue
        if line.startswith(". ") or line.startswith(".\t"):
            path = os.path.expanduser(os.path.expandvars(line[1:].strip()))
            path = os.path.join(base, path)
            if depth > 8:
                warn(f"include nesting too deep: {path}")
                continue
            try:
                with open(path, encoding="utf-8") as fh:
                    sub = parse(fh.read(), os.path.dirname(path), warn, depth + 1)
            except OSError as exc:
                warn(f"include failed: {exc}")
                continue
            for tag, items in sub.items():
                menus.setdefault(cur if tag == ROOT else tag, []).extend(items)
            continue
        f = split_fields(line)
        m = _MARKUP.match(f[0])
        if m and m.group(1) in ("tag", "sep", "back"):
            name, arg = m.groups()
            if name == "tag":
                cur = arg
                menus.setdefault(cur, [])
            elif name == "sep":
                menus[cur].append(Item(kind="sep", desc=arg))
            elif name == "back":
                menus[cur].append(Item(kind="back", desc=arg or "Back"))
            continue
        f += [""] * (5 - len(f))
        item = Item(desc=f[0], cmd=f[1], icon=f[2], workdir=f[3], meta=f[4])
        _command(item)
        menus[cur].append(item)
    return menus


def run_pipe(cmd: str, timeout: float = 5.0) -> list[Item]:
    """Run a ^pipe() command and parse its stdout as a menu."""
    try:
        out = subprocess.run(["sh", "-c", cmd], capture_output=True, text=True, timeout=timeout).stdout
    except (OSError, subprocess.SubprocessError) as exc:
        return [Item(desc=f"pipe failed: {exc}")]
    return parse(out)[ROOT]


def dump(menus: dict[str, list[Item]]) -> str:
    lines = []
    for tag, items in menus.items():
        lines.append(f"[{tag}]")
        for it in items:
            if it.kind == "sep":
                lines.append(f"  ---- {it.desc}")
            elif it.kind == "back":
                lines.append("  <- back")
            else:
                target = (f" -> {it.submenu}" if it.submenu else f" => pipe:{it.pipe}" if it.pipe
                          else f" => search:{it.search}" if it.search else f"  `{it.cmd}`")
                lines.append(f"  {it.desc}{target}")
    return "\n".join(lines)
