#!/usr/bin/env bash
# fetch-allowlist — hook PreToolUse de project-forge (outils WebFetch et WebSearch).
# Seul l'agent scout lit du contenu externe, et seulement sous un catalogue approuvé
# (registry/allowlist.json ou [skills.catalogues] de .claude/profile.md). VISION.md, section 4.
# Logique : hooks/lib/fetch_allowlist.py. Code 0 = autorisé, 2 = bloqué (raison sur stderr).
HOOK_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)" || {
  echo "[project-forge · fetch-allowlist] Action bloquée : dossier du hook introuvable." >&2
  exit 2
}
# shellcheck source=lib/launcher.sh
. "$HOOK_DIR/lib/launcher.sh" || {
  echo "[project-forge · fetch-allowlist] Action bloquée : lanceur introuvable." >&2
  exit 2
}
forge_run fetch_allowlist fetch-allowlist
exit $?
