#!/usr/bin/env bash
# model-router — hook PreToolUse de project-forge (outil Agent, anciennement Task).
# Fait respecter le modèle fixé dans chaque agent du plugin et la délégation
# (seul analyst lance des agents, et seulement des explorer). Voir VISION.md, section 6.
# Logique : hooks/lib/model_router.py. Code 0 = autorisé, 2 = bloqué (raison sur stderr).
HOOK_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)" || {
  echo "[project-forge · model-router] Action bloquée : dossier du hook introuvable." >&2
  exit 2
}
# shellcheck source=lib/launcher.sh
. "$HOOK_DIR/lib/launcher.sh" || {
  echo "[project-forge · model-router] Action bloquée : lanceur introuvable." >&2
  exit 2
}
forge_run model_router model-router
exit $?
