#!/usr/bin/env bash
# Lance la suite de tests des hooks de project-forge.
# Usage : bash tests/run.sh [options de unittest, ex. -v]
# Vérifie d'abord la syntaxe des scripts Bash, puis lance tests/test_*.py avec Python 3.8+.
cd "$(dirname "${BASH_SOURCE[0]}")/.." || exit 1

for script in hooks/*.sh hooks/lib/launcher.sh tests/run.sh; do
  bash -n "$script" || { echo "Erreur de syntaxe Bash : $script" >&2; exit 1; }
done

for py in python3 python py; do
  command -v "$py" >/dev/null 2>&1 || continue
  if "$py" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)' >/dev/null 2>&1 </dev/null; then
    PYTHONDONTWRITEBYTECODE=1 PYTHONIOENCODING=utf-8 exec "$py" -m unittest discover -s tests -p 'test_*.py' "$@"
  fi
done
echo "Python 3.8 ou plus est introuvable (python3, python, py)." >&2
exit 1
