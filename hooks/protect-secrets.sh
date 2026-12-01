#!/usr/bin/env bash
# protect-secrets — hook PreToolUse de project-forge (Read, Edit, Write, MultiEdit,
# NotebookEdit, Grep, Bash, PowerShell).
# Bloque l'accès aux fichiers sensibles : .env*, clés privées, certificats, identifiants.
# Logique : hooks/lib/protect_secrets.py. Code 0 = autorisé, 2 = bloqué (raison sur stderr).
HOOK_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)" || {
  echo "[project-forge · protect-secrets] Action bloquée : dossier du hook introuvable." >&2
  exit 2
}
# shellcheck source=lib/launcher.sh
. "$HOOK_DIR/lib/launcher.sh" || {
  echo "[project-forge · protect-secrets] Action bloquée : lanceur introuvable." >&2
  exit 2
}
forge_run protect_secrets protect-secrets
exit $?
