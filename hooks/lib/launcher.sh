# shellcheck shell=bash
# Lanceur commun aux hooks de project-forge (à « sourcer », pas à exécuter).
#
# Les scripts hooks/*.sh ne contiennent pas de logique : ils trouvent un Python 3.8+ et lui
# passent l'événement JSON (entrée standard). La logique est dans hooks/lib/*.py.
#
# Échec fermé : pour Claude Code, seul le code 2 bloque. Tout autre code non nul (Python absent,
# module introuvable, exception non gérée) laisserait passer l'action : il est donc converti en 2.

forge_run() {
  local module="$1" name="$2" py="" candidate code
  # « python3 » d'abord (Linux, macOS), puis « python » et « py » (Windows). Chaque candidat est
  # essayé pour de vrai : sous Windows, « python3 » peut être un raccourci du Microsoft Store.
  for candidate in python3 python py; do
    command -v "$candidate" >/dev/null 2>&1 || continue
    if "$candidate" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)' >/dev/null 2>&1 </dev/null; then
      py="$candidate"
      break
    fi
  done
  if [ -z "$py" ]; then
    echo "[project-forge · $name] Action bloquée par précaution : Python 3.8 ou plus est introuvable (python3, python, py)." >&2
    return 2
  fi
  PYTHONDONTWRITEBYTECODE=1 PYTHONIOENCODING=utf-8 "$py" "$HOOK_DIR/lib/$module.py"
  code=$?
  if [ "$code" -eq 0 ]; then
    return 0
  fi
  if [ "$code" -ne 2 ]; then
    echo "[project-forge · $name] Action bloquée par précaution : le hook a échoué (code $code)." >&2
  fi
  return 2
}
