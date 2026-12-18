import sys

from .csvparse import dump, parse
import os

if len(sys.argv) == 3 and sys.argv[1] == "--dump":
    print(dump(parse(open(sys.argv[2], encoding="utf-8").read(), os.path.dirname(sys.argv[2]) or ".")))
else:
    sys.exit("usage: python -m mbx_menu --dump file.csv")
