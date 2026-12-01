#!/usr/bin/env bash
# block-destructive — hook PreToolUse de project-forge (outils Bash et PowerShell).
# Bloque les commandes destructrices : suppressions massives, git irréversible, disques,
# élévation de privilèges, code téléchargé exécuté sans relecture.
# Logique : hooks/lib/block_destructive.py. Code 0 = autorisé, 2 = bloqué (raison sur stderr).
HOOK_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)" || {
  echo "[project-forge · block-destructive] Action bloquée : dossier du hook introuvable." >&2
  exit 2
}
# shellcheck source=lib/launcher.sh
. "$HOOK_DIR/lib/launcher.sh" || {
  echo "[project-forge · block-destructive] Action bloquée : lanceur introuvable." >&2
  exit 2
}
forge_run block_destructive block-destructive
exit $?
