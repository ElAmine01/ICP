#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
forge_tool : opérations déterministes de project-forge sur le projet de l'utilisateur.

Python standard uniquement (3.8+). Lancé par l'orchestrateur (skill generate) via Bash :
l'agent generator n'a pas Bash, et une copie exacte ou une empreinte SHA-256 ne doivent pas
dépendre d'un modèle de langage.

Sous-commandes :
  install-hooks  copie les trois hooks de sécurité dans <projet>/.claude/hooks/ et les déclare
   dans <projet>/.claude/settings.json (sans doublon, réglages existants gardés) ;
  lock           écrit <projet>/.claude/forge.lock.json : chaque fichier géré, son type, son
   origine, sa justification et son empreinte SHA-256 ;
  check          contrôle mécanique de la configuration (code 1 s'il y a un problème) ;
  adopt          inscrit dans forge.lock.json une pièce externe adaptée (v0.4 ; agent, règle et
   méthode en v0.6), après avoir revérifié la quarantaine (empreinte, type, scan.json OK,
   SkillSpector lu, catalogue approuvé) ;
  team           vérifie l'équipe composée sur mesure pour le projet (v0.6 ; JSON lu dans un fichier
   ou sur l'entrée standard) et donne ses rôles avec les skills à préparer ;
  kit            catalogues proposés pour un type de projet (v0.6) et pièces de leur kit de base
   (commit figé, empreinte, fonction ou langage servi), d'après registry/allowlist.json, vérifié au passage.

Usage : python3 forge_tool.py <sous-commande> --project <dossier> [--plugin-root <dossier>]
  python3 forge_tool.py adopt --project <dossier> --id <catalogue>/<pièce> --name <nom>
   [--kind skill|agent|rule|methode] --security "<verdict de l'agent security>" --reviewer APPROUVÉ
  python3 forge_tool.py team --project <dossier> --team <fichier JSON, ou - pour l'entrée standard>
  python3 forge_tool.py kit --project <dossier> --type "<[projet.type]>" [--languages python,typescript]
Codes de sortie : 0 = conforme / fait, 1 = problèmes trouvés (check) ou inscription refusée (adopt),
2 = erreur d'utilisation.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import re
import shutil
import sys
from typing import Dict, List, Optional, Tuple

import forge_quarantine as fq  # même dossier scripts/ : identifiants, quarantaine, empreinte

DEFAULT_PLUGIN_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Hooks copiés dans le projet. model-router n'en fait pas partie : il lit la table des agents
# du plugin (agents/*.md) et bloquerait tout lancement d'agent sans le plugin.
PROJECT_HOOKS = ("block-destructive", "protect-secrets", "confine-to-project")
HOOK_FILES = tuple("hooks/{}.sh".format(n) for n in PROJECT_HOOKS) + (
    "hooks/lib/launcher.sh", "hooks/lib/forge_common.py", "hooks/lib/block_destructive.py",
    "hooks/lib/protect_secrets.py", "hooks/lib/confine_to_project.py",
)
PLUGIN_PREFIX = "${CLAUDE_PLUGIN_ROOT}/hooks/"
PROJECT_PREFIX = "$CLAUDE_PROJECT_DIR/.claude/hooks/"
# Un checkout Windows (core.autocrlf) mettrait des fins de ligne CRLF dans les scripts : bash
# échouerait, le hook ne renverrait pas le code 2 et l'action passerait.
HOOKS_GITATTRIBUTES = ("# Scripts des hooks de project-forge : fins de ligne LF obligatoires,\n"
        "# sinon bash échoue sous Windows et le hook ne bloque plus rien.\n* text eol=lf\n")

ALLOWED_MODELS = frozenset({"haiku", "sonnet", "opus"})
# Mots qui ne doivent jamais apparaître dans une règle « allow » : actions sensibles.
SENSITIVE_ALLOW = ("git push", "WebFetch", "WebSearch", "curl", "wget", "install", "npm i ",
        "pip ", "rm -rf", "sudo", "deploy", "forge_lessons")
SECRET_PATTERNS = (
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{20,}"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}"),
    re.compile(r"://[^/\s:@]+:[^/\s@]+@"),  # URL avec identifiants
)
# Chaque règle, skill ou agent généré porte sa justification : <!-- project-forge: source = … -->
JUSTIFICATION_RE = re.compile(r"<!--\s*project-forge:\s*source\s*=\s*(.+?)\s*-->")
FIXED_FILES = (("CLAUDE.md", "claude-md"), (".claude/settings.json", "settings"),
        (".claude/profile.md", "profile"), (".claude/lessons.md", "lessons"))


# Équipe du projet (v0.6, VISION.md, section 7) : composée sur mesure pour chaque projet par le
# skill init, d'après l'analyse et la recherche de domaine ; aucun profil n'est livré.
TEAM_KEYS = frozenset({"titre", "fini", "roles", "livrables"})
DELIVERABLE_KEYS = frozenset({"nom", "outil", "produit_par", "verifie_par"})
ROLE_TOOLS = frozenset({"Read", "Grep", "Glob", "Write", "Edit", "Bash:commandes"})
ROLE_KEYS = frozenset({"nom", "modele", "mission", "outils", "skills", "mcp", "verifie",
        "contenu_hostile"})
# Noms pris par le chef de projet et par les agents du plugin.
RESERVED_ROLES = frozenset({"chef", "chef-de-projet", "advisor", "analyst", "explorer", "generator",
        "reviewer", "scout", "security", "researcher"})
SLUG_RE = re.compile(r"^[a-z][a-z0-9-]{1,40}$")
CONVENTIONS_SKILL = "conventions-projet"
MISSION_SKILL = ".claude/skills/mission/SKILL.md"
# Actions qu'un niveau d'autonomie « prudent » soumet toujours à l'utilisateur.
PRUDENT_ASK = ("Edit", "Write", "MultiEdit", "Bash(git commit", "Bash(git add")
# Claude Code n'injecte que les 32 premiers skills préchargés d'un sous-agent.
PRELOAD_LIMIT = 32
# Catalogues proposés et kit de base (v0.6), section proposed de registry/allowlist.json.
REGISTRY = ("registry", "allowlist.json")
PROPOSED_KEYS = frozenset({"id", "type", "url", "commit", "license", "types", "coche", "proposedBy",
    "verifiedAt", "verification", "note", "kit"})
KIT_KEYS = frozenset({"id", "kind", "path", "sha256", "pour"})
# Types de pièce admis dans un kit : ceux qui deviennent un skill de l'équipe (metier-<rôle>,
# outils-<id>). Un agent ou une règle se choisit projet par projet (skill research), pas dans un kit.
KIT_KINDS = ("skill", "methode")
GITHUB_REPO_RE = re.compile(r"^https://github\.com/[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9._-]{1,100}$")
REPO_PATH_RE = re.compile(r"^[A-Za-z0-9._-]+(?:/[A-Za-z0-9._-]+)*$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class ForgeError(Exception):
    """Erreur d'utilisation : dossier introuvable, JSON invalide, plugin incomplet…"""


# =============================================================================================
# Outils
# =============================================================================================

def sha256_file(path: str) -> str:
    """Empreinte du contenu, fins de ligne normalisées en LF. Un checkout Windows
    (core.autocrlf=true) convertit les fichiers texte en CRLF : sans normalisation, chaque
    fichier paraîtrait « modifié » chez un coéquipier alors que son contenu est identique."""
    with open(path, "rb") as handle:
        data = handle.read()
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def same_content(a: str, b: str) -> bool:
    """Contenu identique, fins de ligne mises à part."""
    with open(a, "rb") as first, open(b, "rb") as second:
        return first.read().replace(b"\r\n", b"\n") == second.read().replace(b"\r\n", b"\n")


def read_text(path: str) -> str:
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def read_json(path: str, default=None):
    if not os.path.exists(path):
        return default
    try:
        return json.loads(read_text(path))
    except ValueError as exc:
        raise ForgeError("{} : JSON invalide ({})".format(path, exc))


def write_text(path: str, text: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


def write_json(path: str, data) -> None:
    write_text(path, json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def frontmatter(text: str) -> Optional[Dict[str, str]]:
    """Clés simples de l'en-tête YAML ; None s'il n'y en a pas ; ForgeError s'il n'est pas fermé."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None
    values = {}  # type: Dict[str, str]
    for line in lines[1:]:
        if line.strip() == "---":
            return values
        match = re.match(r"^([A-Za-z_][\w-]*)\s*:\s*(.*?)\s*$", line)
        if match:
            values[match.group(1)] = match.group(2).strip("'\"")
    raise ForgeError("en-tête YAML non fermé")


def split_list(value: str) -> List[str]:
    return [part.strip() for part in value.strip("[]").split(",") if part.strip()]


def tool_names(value: str) -> set:
    """« Read, Bash(npm test *) » -> {"Read", "Bash"}."""
    return {tool.split("(")[0].strip() for tool in split_list(value)}


def posix_rel(project: str, path: str) -> str:
    return os.path.relpath(path, project).replace(os.sep, "/")


def project_dir(path: str) -> str:
    real = os.path.realpath(path)
    if not os.path.isdir(real):
        raise ForgeError("dossier du projet introuvable : {}".format(path))
    if os.path.dirname(real) == real:
        raise ForgeError("le projet ne peut pas être la racine du disque")
    return real


def plugin_version(plugin_root: str) -> str:
    data = read_json(os.path.join(plugin_root, ".claude-plugin", "plugin.json"), {}) or {}
    return str(data.get("version", "inconnue"))


def declared_commands(settings: dict) -> List[str]:
    hooks = settings.get("hooks")
    if not isinstance(hooks, dict):
        return []
    commands = []
    for group in hooks.get("PreToolUse") or []:
        for hook in (group.get("hooks") or []) if isinstance(group, dict) else []:
            if isinstance(hook, dict):
                commands.append(str(hook.get("command", "")))
    return commands


# =============================================================================================
# install-hooks
# =============================================================================================

def plugin_hook_groups(plugin_root: str) -> List[dict]:
    """Groupes PreToolUse du plugin pour les hooks copiés, commandes réécrites pour le projet."""
    config = read_json(os.path.join(plugin_root, "hooks", "hooks.json"))
    if not isinstance(config, dict):
        raise ForgeError("hooks/hooks.json du plugin introuvable")
    groups = []
    for group in config["hooks"]["PreToolUse"]:
        hooks = []
        for hook in group["hooks"]:
            command = hook.get("command", "")
            if any("/hooks/{}.sh".format(name) in command for name in PROJECT_HOOKS):
                hooks.append(dict(hook, command=command.replace(PLUGIN_PREFIX, PROJECT_PREFIX)))
        if hooks:
            groups.append({"matcher": group["matcher"], "hooks": hooks})
    if len(groups) != len(PROJECT_HOOKS):
        raise ForgeError("hooks/hooks.json ne déclare pas les trois hooks de sécurité")
    return groups


def install_hooks(project: str, plugin_root: str) -> List[str]:
    """Copie les hooks et les déclare. Renvoie le compte rendu, une ligne par action."""
    report = []
    claude = os.path.join(project, ".claude")
    for rel in HOOK_FILES:
        source = os.path.join(plugin_root, rel)
        target = os.path.join(claude, rel)
        if not os.path.isfile(source):
            raise ForgeError("fichier du plugin introuvable : {}".format(rel))
        existed = os.path.exists(target)
        unchanged = existed and same_content(source, target)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        shutil.copyfile(source, target)
        state = "inchangé" if unchanged else ("mis à jour" if existed else "copié")
        report.append("{} : .claude/{}".format(state, rel))
    write_text(os.path.join(claude, "hooks", ".gitattributes"), HOOKS_GITATTRIBUTES)
    report.append("écrit : .claude/hooks/.gitattributes")
    path = os.path.join(claude, "settings.json")
    settings = read_json(path, {})
    if not isinstance(settings, dict):
        raise ForgeError(".claude/settings.json n'est pas un objet JSON")
    existing = declared_commands(settings)
    hooks = settings.get("hooks")
    if not isinstance(hooks, dict):
        hooks = settings["hooks"] = {}
    groups = hooks.setdefault("PreToolUse", [])
    for group in plugin_hook_groups(plugin_root):
        command = group["hooks"][0]["command"]
        if command in existing:
            report.append("déjà déclaré : {}".format(command))
            continue
        groups.append(group)
        report.append("déclaré : {}".format(command))
    write_json(path, settings)
    return report


# =============================================================================================
# lock
# =============================================================================================

def generated_files(project: str) -> List[Tuple[str, str]]:
    """(chemin relatif, type) de tout ce que project-forge gère dans le projet, triés."""
    claude = os.path.join(project, ".claude")
    found = [(rel, kind) for rel, kind in FIXED_FILES if os.path.isfile(os.path.join(project, rel))]
    for root, _dirs, files in os.walk(os.path.join(claude, "rules")):
        found += [(posix_rel(project, os.path.join(root, n)), "rule") for n in files if n.endswith(".md")]
    agents = os.path.join(claude, "agents")
    if os.path.isdir(agents):
        found += [(posix_rel(project, os.path.join(agents, n)), "agent")
                for n in os.listdir(agents) if n.endswith(".md")]
    skills = os.path.join(claude, "skills")
    if os.path.isdir(skills):
        for name in os.listdir(skills):
            if os.path.isfile(os.path.join(skills, name, "SKILL.md")):
                found.append((".claude/skills/{}/SKILL.md".format(name), "skill"))
    found += [(".claude/" + rel, "hook") for rel in HOOK_FILES if os.path.isfile(os.path.join(claude, rel))]
    return sorted(found)


def justification(text: str) -> Optional[dict]:
    match = JUSTIFICATION_RE.search(text)
    if not match:
        return None
    ref = match.group(1)
    for kind in ("analyse", "entretien"):
        if ref.startswith(kind):
            return {"type": kind, "ref": ref}
    return {"type": "autre", "ref": ref}


def profile_value(project: str, ident: str) -> str:
    """Réponse d'une question à trois colonnes de .claude/profile.md (Id | Question | Réponse)."""
    path = os.path.join(project, ".claude", "profile.md")
    if not os.path.isfile(path):
        return "non renseigné"
    for line in read_text(path).splitlines():
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) >= 3 and cells[0] == "[{}]".format(ident):
            return cells[2]
    return "non renseigné"


def build_lock(project: str, plugin_root: str, today: Optional[str] = None) -> dict:
    today = today or datetime.date.today().isoformat()
    previous = read_json(os.path.join(project, ".claude", "forge.lock.json"), {}) or {}
    old_entries = [e for e in previous.get("entries", []) if isinstance(e, dict)]
    # Les entrées externes (v0.4) ne sont gérées que par le skill research : on les garde.
    kept = [e for e in old_entries if e.get("origin") in ("adapted", "external")]
    kept_paths = {e.get("path") for e in kept}
    old = {e.get("path"): e for e in old_entries}
    entries = []
    for rel, kind in generated_files(project):
        if rel in kept_paths:
            continue
        full = os.path.join(project, rel)
        entry = {"path": rel, "kind": kind}
        if kind == "hook":
            entry.update(origin="plugin", template=rel[len(".claude/"):])
        elif kind in ("rule", "skill", "agent"):
            entry["origin"] = "generated"
            entry["justification"] = justification(read_text(full)) or {"type": "absente"}
        else:
            entry["origin"] = "generated"
            entry["justification"] = {"type": "profil", "ref": ".claude/profile.md"}
        entry["sha256"] = sha256_file(full)
        unchanged = old.get(rel, {}).get("sha256") == entry["sha256"]
        entry["installedAt"] = old[rel].get("installedAt", today) if unchanged else today
        entries.append(entry)
    return {
        "lockfileVersion": 1,
        "generator": {"name": "project-forge", "version": plugin_version(plugin_root)},
        "generatedAt": today,
        "profile": ".claude/profile.md",
        "projectType": profile_value(project, "projet.type"),
        "catalogs": previous.get("catalogs", []),
        "entries": entries + kept,
    }


# =============================================================================================
# check
# =============================================================================================

def check_permissions(settings: dict, plugin_root: str) -> List[str]:
    problems = []
    perms = settings.get("permissions") or {}
    lists = {key: list(perms.get(key) or []) for key in ("allow", "ask", "deny")}
    base = read_json(os.path.join(plugin_root, "skills", "generate", "templates", "settings.base.json"))
    for rule in base["permissions"]["deny"]:
        if rule not in lists["deny"]:
            problems.append("settings.json : règle deny du socle absente : {}".format(rule))
    # Mémoire protégée (v0.5) : chaque écriture de lessons.md doit être soumise à l'utilisateur.
    for rule in base["permissions"]["ask"]:
        if "forge_lessons" in rule and rule not in lists["ask"] and rule not in lists["deny"]:
            problems.append("settings.json : règle ask de la mémoire protégée absente : {}".format(rule))
    for rule in lists["allow"]:
        if any(word in rule for word in SENSITIVE_ALLOW):
            problems.append("settings.json : action sensible dans allow : {}".format(rule))
    for first, second in (("allow", "ask"), ("allow", "deny"), ("ask", "deny")):
        for rule in sorted(set(lists[first]) & set(lists[second])):
            problems.append("settings.json : « {} » à la fois dans {} et {}".format(rule, first, second))
    plugins = settings.get("enabledPlugins")
    for name, enabled in (plugins.items() if isinstance(plugins, dict) else []):
        if name.split("@")[0] == "project-forge" and enabled is False:
            problems.append("settings.json : le plugin project-forge est désactivé (ses hooks aussi)")
    if perms.get("defaultMode") == "bypassPermissions":
        problems.append("settings.json : defaultMode bypassPermissions supprime toute confirmation")
    return problems


def check_hooks(project: str, plugin_root: str, settings: dict) -> List[str]:
    """Hooks copiés dans le projet : tous présents, identiques au plugin et déclarés."""
    claude = os.path.join(project, ".claude")
    present = [rel for rel in HOOK_FILES if os.path.exists(os.path.join(claude, rel))]
    commands = " ".join(declared_commands(settings))
    declared = [name for name in PROJECT_HOOKS if PROJECT_PREFIX + name + ".sh" in commands]
    if not present and not declared:
        return []  # hooks fournis par le plugin activé
    problems = []
    for rel in HOOK_FILES:
        target = os.path.join(claude, rel)
        if not os.path.exists(target):
            problems.append("hook manquant : .claude/{}".format(rel))
        elif not same_content(target, os.path.join(plugin_root, rel)):
            problems.append("hook modifié par rapport au plugin : .claude/{}".format(rel))
    for name in PROJECT_HOOKS:
        if name not in declared:
            problems.append("hook non déclaré dans settings.json : {}".format(name))
    if not os.path.isfile(os.path.join(claude, "hooks", ".gitattributes")):
        problems.append(".claude/hooks/.gitattributes absent : un checkout Windows pourrait casser les scripts")
    return problems


def check_agent(rel: str, meta: Optional[Dict[str, str]]) -> List[str]:
    if meta is None:
        return ["{} : en-tête YAML absent".format(rel)]
    problems = []
    if meta.get("name") != os.path.basename(rel)[:-3]:
        problems.append("{} : name « {} » différent du nom du fichier".format(rel, meta.get("name")))
    if not meta.get("description"):
        problems.append("{} : description absente".format(rel))
    tools = tool_names(meta.get("tools", ""))
    if not tools:
        problems.append("{} : tools absent (moindre privilège : lister les outils)".format(rel))
    if tools & {"Agent", "Task"}:
        problems.append("{} : outil Agent interdit aux agents générés".format(rel))
    external = tools & {"WebFetch", "WebSearch"}
    powerful = tools & {"Bash", "Write", "Edit", "MultiEdit", "NotebookEdit"}
    if external and powerful:
        problems.append("{} : lit du contenu externe ({}) et peut agir ({})".format(
            rel, ", ".join(sorted(external)), ", ".join(sorted(powerful))))
    model = meta.get("model", "").lower()
    if model not in ALLOWED_MODELS:
        problems.append("{} : model « {} » ; attendu haiku, sonnet ou opus (jamais inherit)".format(
            rel, model or "absent"))
    return problems


def check_skill(rel: str, meta: Optional[Dict[str, str]]) -> List[str]:
    if meta is None:
        return ["{} : en-tête YAML absent".format(rel)]
    problems = []
    if meta.get("name") != rel.split("/")[-2]:
        problems.append("{} : name « {} » différent du nom du dossier".format(rel, meta.get("name")))
    if not meta.get("description"):
        problems.append("{} : description absente".format(rel))
    if "Bash" in split_list(meta.get("allowed-tools", "")):
        problems.append("{} : allowed-tools pré-approuve tout Bash ; limiter à des commandes précises, "
            "ex. Bash(npm test *)".format(rel))
    return problems


def check_file(project: str, rel: str, kind: str) -> List[str]:
    if kind == "hook":
        return []
    text = read_text(os.path.join(project, rel))
    problems = []
    if "{{" in text:
        problems.append("{} : placeholder {{{{…}}}} non remplacé".format(rel))
    if any(pattern.search(text) for pattern in SECRET_PATTERNS):
        problems.append("{} : contient une valeur qui ressemble à un secret".format(rel))
    if kind in ("rule", "skill", "agent") and not JUSTIFICATION_RE.search(text):
        problems.append("{} : justification absente (<!-- project-forge: source = … -->)".format(rel))
    try:
        meta = frontmatter(text)
    except ForgeError as exc:
        return problems + ["{} : {}".format(rel, exc)]
    if kind == "agent":
        problems += check_agent(rel, meta) + check_preload(project, rel, text)
    elif kind == "skill":
        problems += check_skill(rel, meta)
    return problems


def check_lock(project: str) -> List[str]:
    lock = read_json(os.path.join(project, ".claude", "forge.lock.json"))
    if not isinstance(lock, dict):
        return [".claude/forge.lock.json absent (à créer avec : forge_tool.py lock)"]
    problems = []
    entries = [e for e in lock.get("entries", []) if isinstance(e, dict)]
    for entry in entries:
        full = os.path.join(project, str(entry.get("path", "")))
        if not os.path.isfile(full):
            problems.append("forge.lock.json : fichier absent : {}".format(entry.get("path")))
        elif sha256_file(full) != entry.get("sha256"):
            problems.append("forge.lock.json : empreinte différente, fichier modifié depuis : {}".format(
                entry.get("path")))
        if entry.get("origin") == "adapted":
            problems += check_adapted(entry, lock)
        elif entry.get("origin") == "external":
            problems.append("forge.lock.json : origin « external » non pris en charge : {}".format(entry.get("path")))
    listed = {entry.get("path") for entry in entries}
    for rel, _kind in generated_files(project):
        if rel not in listed:
            problems.append("forge.lock.json : fichier non inventorié : {}".format(rel))
    return problems


def check_adapted(entry: dict, lock: dict) -> List[str]:
    """Entrée d'un skill externe adapté : provenance figée et toutes les vérifications passées."""
    source = entry.get("source") if isinstance(entry.get("source"), dict) else {}
    checks = entry.get("checks") if isinstance(entry.get("checks"), dict) else {}
    spector = checks.get("skillspector") if isinstance(checks.get("skillspector"), dict) else {}
    spector_llm = checks.get("skillspectorLlm") if isinstance(checks.get("skillspectorLlm"), dict) else {}
    catalogs = [c.get("url") for c in (lock.get("catalogs") or []) if isinstance(c, dict)]
    source_kind = source.get("kind", "skill")
    rules = (
        (source_kind in ADOPT_TARGETS and ADOPT_TARGETS[source_kind][1] == entry.get("kind"),
            "type de pièce d'origine absent ou incohérent avec le fichier adapté"),
        (SHA40_RE.match(str(source.get("commit", ""))), "commit figé absent ou invalide"),
        (any(same_repository(source.get("repository"), url) for url in catalogs),
            "dépôt absent des catalogues de forge.lock.json"),
        (SHA64_RE.match(str(entry.get("upstreamSha256", ""))), "upstreamSha256 absent ou invalide"),
        (checks.get("scanner") == "OK", "analyse automatique non OK"),
        (spector.get("recommendation") in ("SAFE", "CAUTION"), "recommandation SkillSpector absente ou bloquante"),
        (spector_llm.get("recommendation") in ("SAFE", "CAUTION"),
            "recommandation de la passe LLM de SkillSpector absente ou bloquante"),
        (checks.get("security") in SECURITY_OK, "verdict security absent ou bloquant"),
        (checks.get("reviewer") == "APPROUVÉ", "relecture du reviewer non approuvée"),
        (entry.get("approvedByUser") is True, "accord de l'utilisateur non enregistré"),
    )
    return ["forge.lock.json : skill adapté {} : {}".format(entry.get("path"), message)
            for ok, message in rules if not ok]


# =============================================================================================
# adopt : inscription d'un skill externe adapté (v0.4)
# =============================================================================================

SKILL_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
# Où va une pièce adaptée, selon son type (v0.6), et son type dans forge.lock.json. Une méthode
# de travail est une procédure en plusieurs étapes lancée à la demande : elle devient un skill.
ADOPT_TARGETS = {
    "skill": (".claude/skills/{}/SKILL.md", "skill"),
    "methode": (".claude/skills/{}/SKILL.md", "skill"),
    "agent": (".claude/agents/{}.md", "agent"),
    "rule": (".claude/rules/{}.md", "rule"),
}
SECURITY_OK = ("RIEN DE SUSPECT DÉTECTÉ", "SUSPECT")
SHA40_RE = re.compile(r"^[0-9a-f]{40}$")
SHA64_RE = re.compile(r"^[0-9a-f]{64}$")


def same_repository(a: object, b: object) -> bool:
    def norm(url: object) -> str:
        text = str(url or "").strip().rstrip("/")
        return (text[:-4] if text.endswith(".git") else text).lower()
    return bool(norm(a)) and norm(a) == norm(b)


def approved_catalog_urls(project: str, plugin_root: str) -> List[str]:
    """[skills.catalogues] de .claude/profile.md et section catalogs de registry/allowlist.json."""
    urls = []
    registry = read_json(os.path.join(plugin_root, "registry", "allowlist.json"), {})
    for catalog in (registry.get("catalogs") or []) if isinstance(registry, dict) else []:
        if isinstance(catalog, dict) and isinstance(catalog.get("url"), str):
            urls.append(catalog["url"])
    path = os.path.join(project, ".claude", "profile.md")
    if os.path.isfile(path):
        for line in read_text(path).splitlines():
            cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
            if cells and cells[0] == "[skills.catalogues]":
                urls += re.findall(r"https://[^\s|<>`\"'()\[\]]+", " ".join(cells[1:]))
    return [url.rstrip(".,;:") for url in urls]


def quarantine_files(base: str) -> Dict[str, bytes]:
    files = {}
    for current, dirs, names in os.walk(base):
        for name in dirs + names:
            full = os.path.join(current, name)
            if os.path.islink(full):
                raise ForgeError("lien symbolique dans la quarantaine : {}".format(full))
            if os.path.isfile(full):
                with open(full, "rb") as handle:
                    files[os.path.relpath(full, base).replace(os.sep, "/")] = handle.read()
    return files


def adopt(project: str, plugin_root: str, ident: str, skill: str, security: str, reviewer: str,
        today: Optional[str] = None, kind: str = "skill") -> dict:
    """Inscrit une pièce adaptée dans forge.lock.json ; ForgeError = inscription refusée.

    skill : nom de la pièce adaptée (dossier du skill, ou nom du fichier d'agent ou de règle).
    """
    today = today or datetime.date.today().isoformat()
    if kind not in ADOPT_TARGETS:
        raise ForgeError("type de pièce inconnu : {!r} (attendu : {})".format(kind, ", ".join(sorted(ADOPT_TARGETS))))
    if not fq.ID_RE.match(ident or ""):
        raise ForgeError("identifiant invalide (attendu : <catalogue>/<pièce>) : {!r}".format(ident))
    if not SKILL_NAME_RE.match(skill or ""):
        raise ForgeError("nom invalide (minuscules, chiffres, tirets) : {!r}".format(skill))
    if security not in SECURITY_OK:
        raise ForgeError("verdict de l'agent security « {} » : inscription refusée".format(security))
    if reviewer != "APPROUVÉ":
        raise ForgeError("verdict du reviewer « {} » : inscription refusée".format(reviewer))
    if kind == "agent" and skill in RESERVED_ROLES:
        raise ForgeError("nom réservé au chef ou à un agent du plugin : {}".format(skill))
    rel = ADOPT_TARGETS[kind][0].format(skill)
    if not os.path.isfile(os.path.join(project, rel)):
        raise ForgeError("version adaptée absente : {}".format(rel))
    target = fq.quarantine_dir(project, ident)
    manifest = read_json(os.path.join(target, "manifest.json"))
    scan = read_json(os.path.join(target, "scan.json"))
    if not isinstance(manifest, dict) or not isinstance(scan, dict):
        raise ForgeError("quarantaine incomplète pour {} : lancez fetch puis scan".format(ident))
    if manifest.get("kind", "skill") != kind or scan.get("kind", "skill") != kind:
        raise ForgeError("la quarantaine contient une pièce de type {}, pas {} ; inscription refusée".format(
            manifest.get("kind", "skill"), kind))
    if scan.get("verdict") != "OK":
        raise ForgeError("analyse automatique : verdict {} ; inscription refusée".format(scan.get("verdict")))
    spector = scan.get("skillspector") if isinstance(scan.get("skillspector"), dict) else {}
    if spector.get("status") != "lu" or spector.get("recommendation") not in ("SAFE", "CAUTION"):
        raise ForgeError("scan.json sans analyse SkillSpector valide ; inscription refusée")
    spector_llm = scan.get("skillspector_llm") if isinstance(scan.get("skillspector_llm"), dict) else {}
    if spector_llm.get("status") != "lu" or spector_llm.get("recommendation") not in ("SAFE", "CAUTION"):
        raise ForgeError("scan.json sans passe LLM de SkillSpector valide ; inscription refusée")
    digest = fq.tree_digest(quarantine_files(os.path.join(target, "files")))
    if not SHA64_RE.match(digest) or digest != manifest.get("sha256") or digest != scan.get("sha256"):
        raise ForgeError("quarantaine modifiée depuis la récupération ou l'analyse ; inscription refusée")
    repository, commit = manifest.get("repository"), manifest.get("commit")
    if not SHA40_RE.match(str(commit or "")):
        raise ForgeError("commit figé invalide dans manifest.json")
    if not any(same_repository(repository, url) for url in approved_catalog_urls(project, plugin_root)):
        raise ForgeError("dépôt {} absent des catalogues approuvés".format(repository))
    lock_path = os.path.join(project, ".claude", "forge.lock.json")
    lock = read_json(lock_path)
    if not isinstance(lock, dict):
        lock = build_lock(project, plugin_root, today)
    catalog = ident.split("/")[0]
    entry = {
        "path": rel, "kind": ADOPT_TARGETS[kind][1], "origin": "adapted",
        "source": {"catalog": catalog, "repository": repository, "commit": commit, "path": manifest.get("path"),
            "kind": kind},
        "upstreamSha256": digest,
        "sha256": sha256_file(os.path.join(project, rel)),
        "checks": {"scanner": "OK",
                "skillspector": {k: spector.get(k) for k in ("version", "recommendation", "score")},
                "skillspectorLlm": {k: spector_llm.get(k) for k in ("version", "recommendation", "score")},
                "security": security, "reviewer": reviewer},
        "approvedByUser": True,
        "installedAt": today,
    }
    entries = [e for e in lock.get("entries", []) if isinstance(e, dict) and e.get("path") != rel]
    lock["entries"] = entries + [entry]
    catalogs = [c for c in (lock.get("catalogs") or []) if isinstance(c, dict)]
    if not any(same_repository(c.get("url"), repository) for c in catalogs):
        catalogs.append({"id": catalog, "url": repository, "addedBy": "user", "addedAt": today})
    lock["catalogs"] = catalogs
    write_json(lock_path, lock)
    return entry


def preloaded_skills(text: str) -> List[str]:
    """Skills du champ skills: de l'en-tête (liste « a, b », « [a, b] » ou liste YAML en tirets)."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return []
    names = []  # type: List[str]
    in_list = False
    for line in lines[1:]:
        if line.strip() == "---":
            break
        if in_list:
            item = re.match(r"^\s+-\s*(.*?)\s*$", line)
            if item:
                names.append(item.group(1).strip("'\""))
                continue
            in_list = False
        match = re.match(r"^skills\s*:\s*(.*?)\s*$", line)
        if match:
            if match.group(1):
                names += [n.strip("'\"") for n in split_list(match.group(1))]
            else:
                in_list = True
    return names


def check_preload(project: str, rel: str, text: str) -> List[str]:
    """Un skill préchargé absent ou désactivé est ignoré SANS ERREUR par Claude Code : on le refuse ici."""
    names = preloaded_skills(text)
    problems = []
    if len(names) > PRELOAD_LIMIT:
        problems.append("{} : {} skills préchargés ; Claude Code n'injecte que les {} premiers".format(
            rel, len(names), PRELOAD_LIMIT))
    seen = set()  # type: set
    for name in names:
        if name in seen:
            problems.append("{} : skill préchargé en double : {}".format(rel, name))
            continue
        seen.add(name)
        if not SLUG_RE.match(name):
            problems.append("{} : skill préchargé « {} » : nom invalide, ou skill d'un plugin qui ne peut "
                "pas être vérifié ; générer le skill dans .claude/skills/".format(rel, name))
            continue
        path = os.path.join(project, ".claude", "skills", name, "SKILL.md")
        if not os.path.isfile(path):
            problems.append("{} : skill préchargé introuvable : .claude/skills/{}/SKILL.md (Claude Code "
                "l'ignorerait sans erreur)".format(rel, name))
            continue
        try:
            meta = frontmatter(read_text(path)) or {}
        except ForgeError:
            continue  # signalé par le contrôle du skill lui-même
        if meta.get("disable-model-invocation", "").lower() == "true":
            problems.append("{} : le skill préchargé {} porte disable-model-invocation: true ; Claude Code "
                "ne peut pas le précharger".format(rel, name))
    return problems


def mission_roles(text: str) -> List[str]:
    """Rôles de la table « ## L'équipe » du skill mission : lignes | `<nom>` | … |."""
    roles, inside = [], False  # type: List[str], bool
    for line in text.splitlines():
        if line.startswith("## "):
            inside = line.strip() == "## L'équipe"
            continue
        match = re.match(r"^\|\s*`([^`]*)`\s*\|", line) if inside else None
        if match:
            roles.append(match.group(1))
    return roles


def check_mission(project: str) -> List[str]:
    """Le skill du chef de projet (v0.6) : lancé par l'utilisateur seulement, rôles existants."""
    path = os.path.join(project, MISSION_SKILL)
    if not os.path.isfile(path):
        return []
    text = read_text(path)
    try:
        meta = frontmatter(text) or {}
    except ForgeError:
        return []  # signalé par le contrôle du skill lui-même
    problems = []
    if meta.get("disable-model-invocation", "").lower() != "true":
        problems.append("{} : disable-model-invocation: true obligatoire (une mission déploie des agents ; "
            "elle ne démarre que par /mission)".format(MISSION_SKILL))
    roles = mission_roles(text)
    if not roles:
        problems.append("{} : table « ## L'équipe » vide ou absente".format(MISSION_SKILL))
    for name in roles:
        if not SLUG_RE.match(name) or name in RESERVED_ROLES:
            problems.append("{} : rôle « {} » invalide ou réservé".format(MISSION_SKILL, name))
        elif not os.path.isfile(os.path.join(project, ".claude", "agents", name + ".md")):
            problems.append("{} : rôle {} sans agent .claude/agents/{}.md".format(MISSION_SKILL, name, name))
    return problems


def check_autonomy(project: str, settings: dict) -> List[str]:
    """Niveau « prudent » (v0.6) : aucune modification ni aucun commit dans allow."""
    if profile_value(project, "equipe.autonomie").lower() != "prudent":
        return []
    permissions = settings.get("permissions") if isinstance(settings.get("permissions"), dict) else {}
    allow = permissions.get("allow") if isinstance(permissions.get("allow"), list) else []
    problems = ["autonomie « prudent » : « {} » ne doit pas être dans allow (chaque modification et "
        "chaque commit sont soumis à l'utilisateur)".format(rule) for rule in allow
        if isinstance(rule, str) and rule.startswith(PRUDENT_ASK)]
    if permissions.get("defaultMode") in ("acceptEdits", "bypassPermissions"):
        problems.append("autonomie « prudent » : defaultMode {} contredit le niveau choisi".format(
            permissions["defaultMode"]))
    return problems


def team_problems(data: object, where: str = "équipe") -> List[str]:
    """Écarts d'une équipe composée pour le projet à son format ; liste vide = équipe valide."""
    if not isinstance(data, dict):
        return ["{} : objet JSON attendu".format(where)]
    problems = []
    if set(data) != TEAM_KEYS:
        problems.append("{} : clés attendues : {}".format(where, ", ".join(sorted(TEAM_KEYS))))
    for key in ("titre", "fini"):
        if not isinstance(data.get(key), str) or not data[key].strip():
            problems.append("{} : {} absent".format(where, key))
    roles = data.get("roles")
    if not isinstance(roles, list) or not roles:
        return problems + ["{} : aucun rôle".format(where)]
    names = set()  # type: set
    shared = {}  # type: Dict[str, str]
    for role in roles:
        if not isinstance(role, dict) or set(role) != ROLE_KEYS:
            problems.append("{} : rôle mal formé (clés attendues : {})".format(where, ", ".join(sorted(ROLE_KEYS))))
            continue
        name = role["nom"]
        label = "{}, rôle {}".format(where, name)
        if not isinstance(name, str) or not SLUG_RE.match(name):
            problems.append("{} : nom invalide (minuscules, chiffres, tirets)".format(label))
        elif name in names:
            problems.append("{} : nom en double".format(label))
        elif name in RESERVED_ROLES:
            problems.append("{} : nom réservé au chef ou à un agent du plugin".format(label))
        names.add(name)
        if role["modele"] not in ALLOWED_MODELS:
            problems.append("{} : modèle « {} » ; attendu haiku, sonnet ou opus".format(label, role["modele"]))
        if not isinstance(role["mission"], str) or not role["mission"].strip():
            problems.append("{} : mission absente".format(label))
        tools = role["outils"]
        if not isinstance(tools, list) or "Read" not in tools or not set(tools) <= ROLE_TOOLS:
            problems.append("{} : outils hors de {} (Read obligatoire ; ni Agent, ni réseau)".format(
                label, ", ".join(sorted(ROLE_TOOLS))))
            tools = []
        acts = set(tools) & {"Write", "Edit", "Bash:commandes"}
        skills = role["skills"]
        if not isinstance(skills, dict) or set(skills) != {"metier", "outils"}:
            problems.append("{} : skills mal formés (clés metier et outils)".format(label))
        else:
            if skills["metier"] is not None and (not isinstance(skills["metier"], str) or not skills["metier"]):
                problems.append("{} : skill métier invalide".format(label))
            tool_skill = skills["outils"]
            if tool_skill is not None:
                if not isinstance(tool_skill, dict) or set(tool_skill) != {"id", "besoin"} \
                        or not isinstance(tool_skill["id"], str) or not SLUG_RE.match(tool_skill["id"]) \
                        or not isinstance(tool_skill["besoin"], str) or not tool_skill["besoin"]:
                    problems.append("{} : skill d'outil mal formé (id, besoin)".format(label))
                elif shared.setdefault(tool_skill["id"], tool_skill["besoin"]) != tool_skill["besoin"]:
                    problems.append("{} : skill d'outil {} décrit autrement par un autre rôle".format(
                        label, tool_skill["id"]))
        mcp = role["mcp"]
        if mcp is not None and (not isinstance(mcp, dict) or set(mcp) != {"outil", "version"}
                or mcp.get("version") != "v0.7"):
            problems.append("{} : mcp mal formé (outil, version v0.7)".format(label))
        if not isinstance(role["verifie"], bool) or not isinstance(role["contenu_hostile"], bool):
            problems.append("{} : verifie et contenu_hostile doivent valoir true ou false".format(label))
        if role["contenu_hostile"] is True and (role["modele"] != "opus" or acts):
            problems.append("{} : lit un contenu hostile : opus, sans écriture ni commande".format(label))
        if role["verifie"] is True and acts & {"Write", "Edit"}:
            problems.append("{} : un rôle de vérification ne modifie rien".format(label))
    # L'équipe est toujours complète : le chef ne produit pas, il faut au moins un rôle qui produit
    # et un rôle qui vérifie.
    team = [r for r in roles if isinstance(r, dict)]
    if not any(r.get("verifie") is True for r in team):
        problems.append("{} : aucun rôle de vérification".format(where))
    if not any(isinstance(r.get("outils"), list) and {"Write", "Edit"} & set(r["outils"]) for r in team):
        problems.append("{} : aucun rôle qui produit".format(where))
    return problems + deliverable_problems(data.get("livrables"), team, where)


def is_producer(role: dict) -> bool:
    return isinstance(role.get("outils"), list) and bool({"Write", "Edit"} & set(role["outils"]))


def deliverable_problems(deliverables: object, roles: List[dict], where: str) -> List[str]:
    """Grille des livrables : chacun a un outil, un rôle qui le produit et un rôle qui le vérifie.

    Un rôle qui écrit doit produire au moins un livrable, un rôle de vérification en vérifier au
    moins un : un rôle sans livrable n'a rien à faire dans l'équipe. Les rôles en lecture seule
    qui ne vérifient pas (inventaire, analyse d'un contenu hostile) sont des rôles d'appui.
    """
    if not isinstance(deliverables, list) or not deliverables:
        return ["{} : aucun livrable (chaque livrable : nom, outil, produit_par, verifie_par)".format(where)]
    problems = []
    by_name = {r.get("nom"): r for r in roles if isinstance(r.get("nom"), str)}
    produced, verified, seen = set(), set(), set()  # type: set, set, set
    for item in deliverables:
        if not isinstance(item, dict) or set(item) != DELIVERABLE_KEYS:
            problems.append("{} : livrable mal formé (clés attendues : {})".format(
                where, ", ".join(sorted(DELIVERABLE_KEYS))))
            continue
        name = item["nom"]
        if not isinstance(name, str) or not name.strip():
            problems.append("{} : livrable sans nom".format(where))
            continue
        label = "{}, livrable « {} »".format(where, name)
        if name.strip().casefold() in seen:
            problems.append("{} : en double".format(label))
        seen.add(name.strip().casefold())
        if not isinstance(item["outil"], str) or not item["outil"].strip():
            problems.append("{} : outil absent (logiciel, langage ou format qui le produit)".format(label))
        for key, check, wanted in (("produit_par", is_producer, "un rôle qui écrit (Write ou Edit)"),
                ("verifie_par", lambda r: r.get("verifie") is True, "un rôle de vérification")):
            names = item[key]
            if not isinstance(names, list) or not names or not all(isinstance(n, str) for n in names) \
                    or len(set(names)) != len(names):
                problems.append("{} : {} attendu : liste de rôles de l'équipe".format(label, key))
                continue
            for role_name in names:
                role = by_name.get(role_name)
                if role is None:
                    problems.append("{} : {} cite un rôle absent de l'équipe : {}".format(label, key, role_name))
                elif not check(role):
                    problems.append("{} : {} n'est pas {}".format(label, role_name, wanted))
            (produced if key == "produit_par" else verified).update(names)
    for role in roles:
        name = role.get("nom")
        if is_producer(role) and name not in produced:
            problems.append("{}, rôle {} : écrit mais ne produit aucun livrable".format(where, name))
        if role.get("verifie") is True and name not in verified:
            problems.append("{}, rôle {} : ne vérifie aucun livrable".format(where, name))
    return problems


def parse_team(text: str) -> dict:
    """Équipe vérifiée, à partir de son texte JSON ; ForgeError si elle est illisible ou invalide."""
    try:
        data = json.loads(text)
    except ValueError as exc:
        raise ForgeError("équipe : JSON illisible ({})".format(exc))
    problems = team_problems(data)
    if problems:
        raise ForgeError("; ".join(problems))
    return data


def read_team(source: Optional[str]) -> dict:
    """Équipe lue dans un fichier, ou sur l'entrée standard si source vaut « - »."""
    if not source:
        raise ForgeError("--team attendu : fichier JSON de l'équipe, ou - pour l'entrée standard")
    if source == "-":
        return parse_team(sys.stdin.buffer.read().decode("utf-8-sig"))
    return parse_team(read_text(source))


def full_team(data: dict) -> dict:
    """Tous les rôles de l'équipe, avec leurs skills préchargés et les skills à préparer.

    L'équipe est complète dès le départ, quelle que soit la taille du projet : le chef de projet
    ne déploie que les rôles utiles à chaque mission.
    """
    roles, skills = [], {}  # type: List[dict], Dict[str, dict]
    def need(name: str, layer: str, purpose: str, role: str) -> None:
        entry = skills.setdefault(name, {"nom": name, "couche": layer, "besoin": purpose, "roles": []})
        entry["roles"].append(role)
    for role in data["roles"]:
        preload = [CONVENTIONS_SKILL]
        need(CONVENTIONS_SKILL, "conventions", "commandes, style et structure du projet (toujours généré)",
            role["nom"])
        if role["skills"]["metier"]:
            name = "metier-" + role["nom"]
            preload.append(name)
            need(name, "metier", role["skills"]["metier"], role["nom"])
        if role["skills"]["outils"]:
            name = "outils-" + role["skills"]["outils"]["id"]
            preload.append(name)
            need(name, "outils", role["skills"]["outils"]["besoin"], role["nom"])
        roles.append({"nom": role["nom"], "modele": role["modele"], "mission": role["mission"],
            "outils": role["outils"], "skills": preload, "mcp": role["mcp"], "verifie": role["verifie"],
            "contenu_hostile": role["contenu_hostile"]})
    return {"titre": data["titre"], "fini": data["fini"],
        "roles": roles, "livrables": data["livrables"], "skills": list(skills.values())}


def kit_piece_problems(piece: object, catalog: str, seen: set) -> List[str]:
    """Écarts d'une pièce du kit de base : provenance figée et fonction ou langage servi."""
    if not isinstance(piece, dict) or set(piece) != KIT_KEYS:
        return ["catalogue proposé {} : pièce mal formée (clés attendues : {})".format(
            catalog, ", ".join(sorted(KIT_KEYS)))]
    ident = piece["id"]
    label = "catalogue proposé {}, pièce {}".format(catalog, ident)
    problems = []
    if not isinstance(ident, str) or not fq.ID_RE.match(ident) or not ident.startswith(catalog + "/"):
        problems.append("{} : id attendu <{}>/<nom>".format(label, catalog))
    elif ident in seen:
        problems.append("{} : id en double".format(label))
    seen.add(ident)
    if piece["kind"] not in KIT_KINDS:
        problems.append("{} : kind « {} » non admis dans un kit (attendu : {})".format(
            label, piece["kind"], ", ".join(KIT_KINDS)))
    path = piece["path"]
    if not isinstance(path, str) or not REPO_PATH_RE.match(path) \
            or any(part in (".", "..") for part in path.split("/")):
        problems.append("{} : chemin invalide dans le dépôt".format(label))
    elif (piece["kind"] in fq.FILE_KINDS) != path.casefold().endswith(".md"):
        problems.append("{} : chemin attendu : un fichier .md pour une méthode, un dossier pour un skill".format(label))
    if not SHA64_RE.match(str(piece["sha256"])):
        problems.append("{} : empreinte SHA-256 absente ou invalide".format(label))
    pour = piece["pour"]
    layer = pour.get("couche") if isinstance(pour, dict) else None
    # L'équipe est composée pour chaque projet : une pièce ne désigne pas un rôle, mais la fonction
    # qu'elle équipe (skill métier du rôle qui la remplit) ou le langage (skill d'outil).
    key = {"metier": "fonction", "outils": "langage"}.get(layer)
    if key is None or set(pour) != {"couche", key} or not isinstance(pour[key], str) or not SLUG_RE.match(pour[key]):
        problems.append("{} : pour attendu {{couche: metier, fonction}} ou {{couche: outils, langage}}".format(label))
    return problems


def registry_problems(data: object, plugin_root: str) -> List[str]:
    """Écarts de registry/allowlist.json ; liste vide = liste blanche valide."""
    if not isinstance(data, dict):
        return ["allowlist.json : objet JSON attendu"]
    problems = []
    for key in ("catalogs", "entries"):
        if not isinstance(data.get(key), list):
            problems.append("allowlist.json : section {} absente ou invalide".format(key))
    proposed = data.get("proposed", [])
    if not isinstance(proposed, list):
        return problems + ["allowlist.json : section proposed invalide"]
    approved = [c.get("url") for c in data.get("catalogs") or [] if isinstance(c, dict)]
    ids, pieces = set(), set()  # type: set, set
    for catalog in proposed:
        if not isinstance(catalog, dict) or set(catalog) != PROPOSED_KEYS:
            problems.append("allowlist.json : catalogue proposé mal formé (clés attendues : {})".format(
                ", ".join(sorted(PROPOSED_KEYS))))
            continue
        ident = catalog["id"]
        label = "catalogue proposé {}".format(ident)
        if not isinstance(ident, str) or not SLUG_RE.match(ident) or ident in ids:
            problems.append("{} : id invalide ou en double".format(label))
            ident = "?"
        ids.add(ident)
        if catalog["type"] != "github-repo" or not isinstance(catalog["url"], str) \
                or not GITHUB_REPO_RE.match(catalog["url"]):
            problems.append("{} : attendu un dépôt https://github.com/<propriétaire>/<dépôt>".format(label))
        # Proposé n'est pas approuvé : seul l'utilisateur fait passer un catalogue dans catalogs.
        if any(same_repository(catalog["url"], url) for url in approved):
            problems.append("{} : déjà dans catalogs, il serait approuvé sans l'utilisateur".format(label))
        if not SHA40_RE.match(str(catalog["commit"])):
            problems.append("{} : commit figé absent ou invalide (SHA de 40 caractères)".format(label))
        for key in ("license", "verification", "note"):
            if not isinstance(catalog[key], str) or not catalog[key].strip():
                problems.append("{} : {} absent".format(label, key))
        if not isinstance(catalog["coche"], bool) or catalog["proposedBy"] != "project-forge" \
                or not DATE_RE.match(str(catalog["verifiedAt"])):
            problems.append("{} : coche (true/false), proposedBy (project-forge) ou verifiedAt invalide".format(label))
        types = catalog["types"]
        if not isinstance(types, list) or not types or len(set(map(str, types))) != len(types) \
                or not all(isinstance(t, str) and t.strip() for t in types):
            problems.append("{} : types de projet absents ou invalides".format(label))
        kit = catalog["kit"]
        if not isinstance(kit, list):
            problems.append("{} : kit invalide".format(label))
            continue
        targets = set()  # type: set
        for piece in kit:
            found = kit_piece_problems(piece, ident, pieces)
            problems += found
            if not found:
                target = tuple(sorted((k, v) for k, v in piece["pour"].items()))
                if target in targets:
                    problems.append("{}, pièce {} : même place qu'une autre pièce".format(label, piece["id"]))
                targets.add(target)
    return problems


def load_registry(plugin_root: str) -> dict:
    """registry/allowlist.json vérifié ; ForgeError s'il est absent ou invalide."""
    data = read_json(os.path.join(plugin_root, *REGISTRY))
    problems = registry_problems(data, plugin_root)
    if problems:
        raise ForgeError("; ".join(problems))
    return data


def kit_for(registry: dict, project_type: str, languages: Optional[List[str]] = None) -> List[dict]:
    """Catalogues proposés pour un type de projet ([projet.type]), avec les pièces utiles du kit.

    languages : langages du projet ([stack.langages]) ; None = tous. Une pièce métier équipe le rôle
    de l'équipe qui remplit sa fonction (skill metier-<rôle>), une pièce de langage le skill d'outil
    du langage : c'est le plan du skill init qui fait le lien, l'équipe étant composée par projet.
    """
    wanted = None if languages is None else {l.strip().lower() for l in languages if l.strip()}
    kind = (project_type or "").strip().casefold()
    result = []
    for catalog in registry.get("proposed", []):
        if kind not in {t.strip().casefold() for t in catalog["types"]}:
            continue
        pieces = []
        for piece in catalog["kit"]:
            pour = piece["pour"]
            if pour["couche"] == "outils" and wanted is not None and pour["langage"] not in wanted:
                continue
            pieces.append(dict(piece))
        result.append({"catalogue": catalog["id"], "url": catalog["url"], "commit": catalog["commit"],
            "license": catalog["license"], "coche": catalog["coche"], "note": catalog["note"],
            "verification": catalog["verification"], "pieces": pieces})
    return result


def check_config(project: str, plugin_root: str) -> List[str]:
    """Liste des problèmes de la configuration ; liste vide = conforme."""
    settings = read_json(os.path.join(project, ".claude", "settings.json"))
    if not isinstance(settings, dict):
        return [".claude/settings.json absent ou invalide"]
    problems = check_permissions(settings, plugin_root) + check_hooks(project, plugin_root, settings)
    for rel, kind in generated_files(project):
        problems += check_file(project, rel, kind)
    problems += check_mission(project) + check_autonomy(project, settings)
    return problems + check_lock(project)


# =============================================================================================
# Point d'entrée
# =============================================================================================

def main(argv: Optional[List[str]] = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(prog="forge_tool",
            description="Opérations déterministes de project-forge sur un projet.")
    parser.add_argument("command", choices=("install-hooks", "lock", "check", "adopt", "team", "kit"))
    parser.add_argument("--project", required=True, help="dossier du projet à configurer")
    parser.add_argument("--plugin-root", default=DEFAULT_PLUGIN_ROOT, help="racine du plugin")
    parser.add_argument("--id", dest="ident", help="adopt : <catalogue>/<skill> en quarantaine")
    parser.add_argument("--skill", "--name", dest="skill",
            help="adopt : nom de la pièce adaptée (.claude/skills/<nom>/, .claude/agents/<nom>.md, .claude/rules/<nom>.md)")
    parser.add_argument("--kind", default="skill", help="adopt : skill (défaut), agent, rule ou methode")
    parser.add_argument("--security", help="adopt : verdict de l'agent security")
    parser.add_argument("--reviewer", help="adopt : verdict du reviewer")
    parser.add_argument("--team", help="team : fichier JSON de l'équipe composée, ou - pour l'entrée standard")
    parser.add_argument("--type", dest="project_type", help="kit : type du projet ([projet.type])")
    parser.add_argument("--languages", help="kit : langages du projet, séparés par des virgules (défaut : tous)")
    args = parser.parse_args(argv)
    try:
        project = project_dir(args.project)
        plugin_root = os.path.realpath(args.plugin_root)
        if args.command == "adopt":
            try:
                entry = adopt(project, plugin_root, args.ident, args.skill, args.security, args.reviewer,
                    kind=args.kind)
            except (ForgeError, fq.ForgeError) as exc:
                print("REFUSÉ : {}".format(exc), file=sys.stderr)
                return 1
            print("inscrit : {} (adapté de {}@{}, empreinte d'origine {})".format(
                entry["path"], entry["source"]["repository"], entry["source"]["commit"][:12], entry["upstreamSha256"][:12]))
            return 0
        if args.command == "team":
            print(json.dumps(full_team(read_team(args.team)), ensure_ascii=False, indent=2))
            return 0
        if args.command == "kit":
            if not args.project_type or not args.project_type.strip():
                raise ForgeError("--type attendu : le type du projet ([projet.type])")
            languages = None if args.languages is None else args.languages.split(",")
            print(json.dumps(kit_for(load_registry(plugin_root), args.project_type, languages),
                ensure_ascii=False, indent=2))
            return 0
        if args.command == "install-hooks":
            for line in install_hooks(project, plugin_root):
                print(line)
            return 0
        if args.command == "lock":
            lock = build_lock(project, plugin_root)
            write_json(os.path.join(project, ".claude", "forge.lock.json"), lock)
            print("forge.lock.json : {} entrée(s)".format(len(lock["entries"])))
            return 0
        problems = check_config(project, plugin_root)
        count = len(generated_files(project))
    except (ForgeError, OSError, KeyError) as exc:
        print("ERREUR : {}".format(exc), file=sys.stderr)
        return 2
    for problem in problems:
        print("PROBLÈME : " + problem)
    print("{} problème(s) — {} fichier(s) contrôlé(s)".format(len(problems), count))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
