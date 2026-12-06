#!/usr/bin/env bash
# Every key in lists/keys.csv has a <keybind> in rc.xml and the other way round.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
csv=$(grep -v '^\s*\(#\|$\)' "$root/lists/keys.csv" | python3 -c 'import csv,sys; [print(r[0]) for r in csv.reader(sys.stdin)]' | sort -u)
rc=$(python3 -c 'import re,sys; s=re.sub(r"<!--.*?-->","",open(sys.argv[1]).read(),flags=re.S); [print(k.replace("XF86_","XF86")) for k in re.findall(r"<keybind key=\"([^\"]+)\"",s)]' "$root/configs/mabox-labwc-ce/rc.xml" | sort -u)
a=$(comm -23 <(echo "$csv") <(echo "$rc")); b=$(comm -13 <(echo "$csv") <(echo "$rc"))
[[ -z $a ]] || echo "in keys.csv, not in rc.xml:" "$a"
[[ -z $b ]] || echo "in rc.xml, not in keys.csv:" "$b"
[[ -z $a$b ]] && echo "keys ok: $(echo "$csv" | wc -l)"
