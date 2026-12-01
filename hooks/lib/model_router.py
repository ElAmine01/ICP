# -*- coding: utf-8 -*-
"""
model-router : hook PreToolUse de project-forge pour l'outil Agent (anciennement Task).

Fait respecter la répartition des modèles et la délégation de VISION.md, section 6 :
  1. un agent du plugin (« project-forge:<nom> ») ne peut être lancé qu'avec le modèle fixé
     dans son fichier agents/<nom>.md, ou sans modèle demandé (c'est alors le sien qui
     s'applique) ; tout autre modèle, « inherit » compris, est bloqué ;
  2. un type d'agent « project-forge:… » qui n'existe pas dans agents/ est bloqué ;
  3. depuis un sous-agent du plugin : « analyst » ne peut lancer que « explorer » ; les
     autres agents du plugin ne peuvent rien lancer.
Les agents de l'utilisateur (sans préfixe « project-forge: ») lancés depuis la conversation
principale ne sont pas concernés.

Le hook BLOQUE au lieu de corriger la demande : la réécriture de l'entrée de l'outil Agent par
un hook n'est pas fiable. Claude relance alors sans préciser de modèle.

L'appelant est identifié par les champs agent_id / agent_type de l'événement, présents quand
l'outil est appelé depuis un sous-agent. S'ils manquent, seuls le type et le modèle demandés
sont contrôlés (voir SECURITY.md).

Code 0 : autorisé. Code 2 : bloqué, raison sur stderr. Toute erreur bloque (échec fermé).
"""
from __future__ import annotations

import json
import os
import re
import sys
from typing import Dict, Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import forge_common as fc  # noqa: E402

NAME = "model-router"

PLUGIN_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
AGENT_TOOLS = frozenset({"Agent", "Task"})
# Qui peut lancer qui, parmi les agents du plugin (VISION.md, section 6).
DELEGATION = {"analyst": frozenset({"explorer"})}

_FRONTMATTER_KEY_RE = re.compile(r"^([A-Za-z_][\w-]*)\s*:\s*(.*?)\s*$")


# =============================================================================================
# Table des agents, lue dans agents/*.md (source unique de vérité)
# =============================================================================================

def read_frontmatter(path: str) -> Dict[str, str]:
    """Clés simples (clé: valeur) de l'en-tête YAML d'un fichier d'agent."""
    with open(path, encoding="utf-8") as handle:
        lines = handle.read().splitlines()
    if not lines or lines[0].strip() != "---":
        raise fc.HookError("en-tête absent dans {}".format(path))
    values = {}  # type: Dict[str, str]
    for line in lines[1:]:
        if line.strip() == "---":
            return values
        match = _FRONTMATTER_KEY_RE.match(line)
        if match:
            values[match.group(1)] = match.group(2).strip("'\"")
    raise fc.HookError("en-tête non fermé dans {}".format(path))


def plugin_name(root: str = PLUGIN_ROOT) -> str:
    with open(os.path.join(root, ".claude-plugin", "plugin.json"), encoding="utf-8") as handle:
        name = json.load(handle).get("name")
    if not isinstance(name, str) or not name:
        raise fc.HookError("nom du plugin absent de plugin.json")
    return name


def agent_models(root: str = PLUGIN_ROOT) -> Dict[str, str]:
    """{nom de l'agent: modèle} pour chaque fichier agents/*.md du plugin."""
    folder = os.path.join(root, "agents")
    table = {}  # type: Dict[str, str]
    for entry in sorted(os.listdir(folder)):
        if not entry.endswith(".md"):
            continue
        meta = read_frontmatter(os.path.join(folder, entry))
        name, model = meta.get("name"), meta.get("model")
        if not name or not model:
            raise fc.HookError("agents/{} : « name » ou « model » manquant".format(entry))
        table[name] = model.lower()
    if not table:
        raise fc.HookError("aucun agent trouvé dans {}".format(folder))
    return table


# =============================================================================================
# Décision
# =============================================================================================

def _short(agent_type: str, prefix: str) -> Optional[str]:
    """« project-forge:analyst » -> « analyst » ; None pour un agent hors du plugin."""
    # Comparaison sans casse : « Project-Forge:explorer » ne doit pas échapper au contrôle.
    if not agent_type.lower().startswith(prefix.lower()):
        return None
    return agent_type[len(prefix):].lower()


def decide(event: dict, table: Dict[str, str], plugin: str) -> Optional[str]:
    data = fc.tool_input(event)
    target = data.get("subagent_type") or "general-purpose"
    requested = data.get("model")
    if not isinstance(target, str):
        raise fc.HookError("subagent_type invalide")
    if requested is not None and not isinstance(requested, str):
        raise fc.HookError("model invalide")
    requested = (requested or "").strip().lower()
    prefix = plugin + ":"
    target_short = _short(target, prefix)
    
    # 1. Qui lance ? (champs présents seulement dans un sous-agent)
    caller = event.get("agent_type") if event.get("agent_id") else None
    caller_short = _short(caller, prefix) if isinstance(caller, str) else None
    if caller_short is not None:
        allowed = DELEGATION.get(caller_short, frozenset())
        if target_short is None or target_short not in allowed:
            if allowed:
                rule = "{} ne peut lancer que : {}".format(caller_short, ", ".join(
                        prefix + a for a in sorted(allowed)))
            else:
                rule = "{} ne lance aucun sous-agent".format(caller_short)
            return ("Lancement bloqué : {} a demandé l'agent « {} ». Règle : {} "
                    "(VISION.md, section 6).".format(caller, target, rule))
    
    # 2. Quel agent ? Les agents de l'utilisateur ne sont pas concernés.
    if target_short is None:
        return None
    expected = table.get(target_short)
    if expected is None:
        return ("Lancement bloqué : l'agent « {} » n'existe pas dans project-forge (agents "
                "connus : {}).".format(target, ", ".join(prefix + n for n in sorted(table))))
    
    # 3. Quel modèle ? Aucun (celui de l'agent s'applique) ou exactement le sien.
    if requested and requested != expected:
        return ("Lancement bloqué : l'agent « {} » doit tourner sur {} (fixé dans agents/{}.md), "
                "mais le modèle « {} » a été demandé. Relancez-le SANS préciser de modèle : celui "
                "de l'agent s'appliquera.".format(target, expected, target_short, requested))
    return None


def check(event: dict, ctx: fc.Context) -> Optional[str]:
    if event.get("tool_name") not in AGENT_TOOLS:
        return None
    return decide(event, agent_models(), plugin_name())


if __name__ == "__main__":
    sys.exit(fc.run_hook(NAME, check))
