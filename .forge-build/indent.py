import re, sys
src, dst = sys.argv[1], sys.argv[2]
lines = open(src, encoding="utf-8").read().replace("\r\n", "\n").split("\n")
bad = [i + 1 for i, line in enumerate(lines) if line.strip() and not re.match(r"^\d\|", line)]
if bad: sys.exit("%s : lignes sans niveau : %s" % (src, bad[:20]))
out = ["    " * int(line[0]) + line[2:] if line.strip() else "" for line in lines]
open(dst, "w", encoding="utf-8", newline="\n").write("\n".join(out).rstrip("\n") + "\n")
print("OK %s -> %s (%d lignes)" % (src, dst, len(out)))
