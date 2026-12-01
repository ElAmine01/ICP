#!/usr/bin/env bash
# confine-to-project — hook PreToolUse de project-forge (Edit, Write, MultiEdit, NotebookEdit,
# Bash, PowerShell).
# Bloque toute écriture, suppression ou déplacement hors du dossier du projet (les dossiers
# temporaires du système restent autorisés) ainsi que les écritures directes dans .git/.
# Logique : hooks/lib/confine_to_project.py. Code 0 = autorisé, 2 = bloqué (raison sur stderr).
HOOK_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)" || {
  echo "[project-forge · confine-to-project] Action bloquée : dossier du hook introuvable." >&2
  exit 2
}
# shellcheck source=lib/launcher.sh
. "$HOOK_DIR/lib/launcher.sh" || {
  echo "[project-forge · confine-to-project] Action bloquée : lanceur introuvable." >&2
  exit 2
}
forge_run confine_to_project confine-to-project
exit $?
