# -*- coding: utf-8 -*-
"""
block-destructive : hook PreToolUse de project-forge pour les outils Bash et PowerShell.

Bloque les commandes dont l'effet est destructeur et difficile, voire impossible, à annuler :
  1. élévation de privilèges (sudo, doas, su…) : elle annule toutes les autres protections ;
  2. suppressions récursives (rm -r, Remove-Item -Recurse, rd /s, find -delete) qui visent la
     racine du disque, le dossier personnel, la racine du projet, un dossier parent du projet,
     le dossier .git, un chemin hors du projet ou un chemin impossible à déterminer ;
  3. chmod/chown/chgrp récursifs ailleurs que dans un sous-dossier du projet ;
  4. opérations git irréversibles (push forcé, suppression distante, push vers main/master,
     reset --hard, clean -f, branch -D, checkout/restore qui écrasent le travail en cours,
     stash clear/drop, réécriture d'historique) ;
  5. disques et machine : formatage, partitionnement, effacement, écriture brute sur un
     périphérique, arrêt ou redémarrage ;
  6. code reçu par un tube et exécuté sans relecture (curl … | sh) et bombe fork.

Code 0 : autorisé. Code 2 : bloqué, raison sur stderr. Toute erreur bloque (échec fermé).
Les écritures hors du projet en général relèvent de confine-to-project.
"""
from __future__ import annotations

import os
import re
import sys
from typing import Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import forge_common as fc  # noqa: E402

NAME = "block-destructive"

HINT = ("Si cette action est vraiment voulue, demandez à l'utilisateur de la lancer lui-même, "
        "en dehors de Claude Code.")

# 1. Élévation de privilèges : une commande lancée en administrateur peut tout effacer et
#    échappe aux protections du projet.
ELEVATION = frozenset({"sudo", "doas", "su", "pkexec", "run0", "runas", "gsudo"})

# 5. Formatage, partitionnement, effacement : aucune annulation possible.
DISK_TOOLS = frozenset({
    "mke2fs", "mkswap", "wipefs", "fdisk", "sfdisk", "cfdisk", "gdisk", "sgdisk", "parted",
    "shred", "diskpart", "format-volume", "clear-disk", "initialize-disk", "remove-partition",
    "cipher",  # « cipher /w » efface l'espace libre d'un volume
})
# Arrêt ou redémarrage : la session et le travail en cours sont perdus.
SHUTDOWN = frozenset({"shutdown", "reboot", "halt", "poweroff", "stop-computer",
        "restart-computer"})
# Pseudo-périphériques sans danger comme cible d'écriture.
SAFE_DEVICES = frozenset({"/dev/null", "/dev/stdout", "/dev/stderr", "/dev/tty", "/dev/zero"})

# 2. Suppressions PowerShell et cmd.exe (alias compris).
PS_REMOVE = frozenset({"remove-item", "ri", "rm", "del", "erase", "rd", "rmdir"})
PS_VALUE_NAMES = ("path", "literalpath", "filter", "include", "exclude", "credential", "stream")
# Filtres de « find » qui restreignent ce que -delete efface. Sans l'un d'eux,
# « find X -delete » vide X entièrement.
FIND_FILTERS = frozenset({
    "-name", "-iname", "-path", "-ipath", "-wholename", "-iwholename", "-regex", "-iregex",
    "-empty", "-newer", "-mtime", "-mmin", "-atime", "-amin", "-ctime", "-cmin", "-size",
})

# 6. Bombe fork : « :(){ :|:& };: » et ses variantes nommées.
FORK_BOMB_RE = re.compile(r"([\w:.-]+)\s*\(\)\s*\{[^}]*?\1\s*\|\s*\1\s*&")

# 4. Branches protégées : on ne pousse jamais directement dessus (CLAUDE.md, règles Git).
PROTECTED_BRANCHES = frozenset({"main", "master"})


# =============================================================================================
# Outils
# =============================================================================================

def _same(a: str, b: str) -> bool:
    return os.path.normcase(a) == os.path.normcase(b)


def _is_raw_device(token: str) -> bool:
    """Vrai pour un disque ou une partition (/dev/sda, \\\\.\\PhysicalDrive0)."""
    text = fc.unquote(token).replace("\\", "/").lower()
    if text.startswith(("//./", "//?/")):
        return True
    if text.startswith("/dev/"):
        return not (text in SAFE_DEVICES or text.startswith("/dev/fd/") or fc.is_device(token))
    return False


def _glob_dir(token: str) -> str:
    """Dossier dans lequel un joker s'étend : « build/*.o » -> build, « /* » -> /, « * » -> ."""
    first = min(token.find(c) for c in "*?[" if c in token)
    head = token[:first].replace("\\", "/")
    cut = head.rfind("/")
    if cut < 0:
        return "."
    if cut == 0 or (cut == 2 and head[1] == ":"):
        return head[:cut + 1]  # racine : « / » ou « C:/ »
    return head[:cut]


def _glob_is_total(token: str) -> bool:
    """Vrai si le dernier élément n'est fait que de jokers (« * », « .* », « *.* ») : tout le
    contenu du dossier est visé."""
    last = re.split(r"[\\/]", token.rstrip("/\\"))[-1]
    return bool(last) and re.fullmatch(r"[*?.]+", last) is not None


def _what(ctx: fc.Context, path: str) -> str:
    """Nom lisible de ce que désigne `path`, pour expliquer le blocage."""
    if fc.is_fs_root(path):
        return "la racine du disque ({})".format(path)
    if _same(path, ctx.project_dir):
        return "la racine du projet ({})".format(path)
    if fc.is_within(ctx.home, path):
        return "le dossier personnel ou l'un de ses parents ({})".format(path)
    if fc.is_within(ctx.project_dir, path):
        return "un dossier parent du projet ({})".format(path)
    if fc.is_within(path, os.path.join(ctx.project_dir, ".git")):
        return "l'historique git du projet ({})".format(path)
    return "un chemin hors du projet ({})".format(path)


def _mass_target_problem(ctx: fc.Context, seg: fc.Segment, token: str, verb: str) -> Optional[str]:
    """Contrôle la cible d'une opération récursive (suppression, chmod -R…).
    Autorisé : un sous-dossier du projet (hors .git) ou un dossier temporaire."""
    glob = fc.has_glob(token)
    where = _glob_dir(token) if glob else token
    path = ctx.resolve(where, seg.cwd)
    if path is None:
        return ("{} « {} » : la cible ne peut pas être déterminée (variable inconnue ou dossier "
                "courant inconnu). Une opération récursive exige une cible explicite.".format(verb, token))
    if ctx.in_temp(path):
        return None
    if fc.is_within(path, os.path.join(ctx.project_dir, ".git")):
        return "{} « {} » viserait {}.".format(verb, token, _what(ctx, path))
    # Un joker partiel (« *.pyc ») à la racine du projet reste ciblé ; un joker total (« * »)
    # revient à vider le dossier : il faut alors un sous-dossier strict du projet.
    strict = (not glob) or _glob_is_total(token)
    if fc.is_within(path, ctx.project_dir, strict=strict):
        return None
    what = ("le contenu de " if glob else "") + _what(ctx, path)
    detail = "" if glob else fc.describe_path(path)
    return "{} « {} » viserait {}{}.".format(verb, token, what, " — " + detail if detail else "")


# =============================================================================================
# Règles
# =============================================================================================

def _elevation_problem(seg: fc.Segment) -> Optional[str]:
    words = [fc.command_name(w) for w in seg.prefix] + ([seg.name] if seg.argv else [])
    for word in words:
        if word in ELEVATION:
            return ("élévation de privilèges ({}) : une commande lancée en administrateur peut "
                    "tout modifier et échappe aux protections du projet.".format(word))
    return None


def _check_targets(ctx: fc.Context, seg: fc.Segment, targets, verb: str) -> Optional[str]:
    for token in targets:
        reason = _mass_target_problem(ctx, seg, token, verb)
        if reason:
            return reason
    return None


def _rm_problem(ctx: fc.Context, seg: fc.Segment) -> Optional[str]:
    ops, named = fc.operands(seg.args)
    if "--no-preserve-root" in named:
        return "rm --no-preserve-root désactive la protection de la racine du disque."
    recursive = "--recursive" in named or any(
        fc.short_cluster_has(k, "r") or fc.short_cluster_has(k, "R") for k in named)
    if not recursive:
        return None  # suppression simple : confine-to-project contrôle l'emplacement
    if seg.via_xargs:
        return ("suppression récursive dont les cibles viennent de l'entrée standard (xargs) : "
                "impossible de savoir ce qui serait effacé.")
    return _check_targets(ctx, seg, ops, "Suppression récursive de")


def _ps_remove_problem(ctx: fc.Context, seg: fc.Segment) -> Optional[str]:
    named, positionals = fc.ps_params(seg.args, PS_VALUE_NAMES)
    if not (fc.ps_switch(named, "recurse") or "/s" in named):
        return None
    if seg.via_xargs:
        return "suppression récursive dont les cibles sont inconnues."
    targets = named.get("path", []) + named.get("literalpath", []) + positionals
    return _check_targets(ctx, seg, targets, "Suppression récursive de")


def _find_delete_problem(ctx: fc.Context, seg: fc.Segment) -> Optional[str]:
    starts, expression = fc.split_find_args(seg.args)
    if "-delete" not in expression:
        return None
    starts = starts or ["."]
    if not any(word in FIND_FILTERS for word in expression):
        return _check_targets(ctx, seg, starts, "find -delete sans filtre sur")
    # Effacement filtré : le point de départ peut être la racine du projet, pas au-delà.
    git_dir = os.path.join(ctx.project_dir, ".git")
    for token in starts:
        path = ctx.resolve(token, seg.cwd)
        if path is None:
            return "find -delete depuis « {} » : point de départ indéterminable.".format(token)
        inside = fc.is_within(path, ctx.project_dir) and not fc.is_within(path, git_dir)
        if not (inside or ctx.in_temp(path)):
            return "find -delete depuis « {} » viserait {}.".format(token, _what(ctx, path))
    return None


def _removal_problem(ctx: fc.Context, seg: fc.Segment) -> Optional[str]:
    if seg.shell == "bash" and seg.name == "rm":
        return _rm_problem(ctx, seg)
    if seg.shell == "powershell" and seg.name in PS_REMOVE:
        return _ps_remove_problem(ctx, seg)
    if seg.shell == "bash" and seg.name == "find":
        return _find_delete_problem(ctx, seg)
    return None


def _permission_problem(ctx: fc.Context, seg: fc.Segment) -> Optional[str]:
    if seg.shell != "bash" or seg.name not in ("chmod", "chown", "chgrp"):
        return None
    ops, named = fc.operands(seg.args, ("--reference",))
    recursive = "--recursive" in named or any(fc.short_cluster_has(k, "R") for k in named)
    if not recursive:
        return None
    targets = ops if "--reference" in named else ops[1:]
    return _check_targets(ctx, seg, targets, "{} récursif sur".format(seg.name))


def _disk_problem(seg: fc.Segment) -> Optional[str]:
    name = seg.name
    if name in DISK_TOOLS or name.startswith("mkfs"):
        return "{} formate, partitionne ou efface des données sans retour possible.".format(name)
    if name == "format" and any(re.fullmatch(r"[A-Za-z]:\\?", a) for a in seg.args):
        return "format formaterait un lecteur entier."
    if name in SHUTDOWN:
        return "{} arrêterait ou redémarrerait la machine.".format(name)
    if name == "init" and seg.args[:1] in (["0"], ["6"]):
        return "init {} arrêterait ou redémarrerait la machine.".format(seg.args[0])
    if name == "systemctl" and any(a in ("poweroff", "reboot", "halt", "kexec") for a in seg.args):
        return "systemctl arrêterait ou redémarrerait la machine."
    devices = []
    if name == "dd":
        devices += [a[3:] for a in seg.args if a.startswith("of=")]
    if name == "tee":
        devices += [a for a in seg.args if not a.startswith("-")]
    devices += [t for op, t in seg.redirects if op in fc.WRITE_REDIRECT_OPS and not fc.is_fd_dup(op, t)]
    for target in devices:
        if _is_raw_device(target):
            return "écriture directe sur le périphérique {} (données du disque détruites).".format(target)
    return None


GIT_VALUE_OPTIONS = {
    "push": ("-o", "--push-option", "--repo", "--receive-pack", "--exec"),
    "checkout": ("-b", "-B", "--orphan", "--conflict", "--pathspec-from-file"),
    "restore": ("-s", "--source", "--pathspec-from-file"),
    "branch": ("-u", "--set-upstream-to", "--contains", "--no-contains", "--merged",
            "--no-merged", "--points-at", "--sort", "--format"),
}


def _git_push_problem(ctx: fc.Context, seg: fc.Segment, ops, flags, short, dirs) -> Optional[str]:
    if any(f.startswith("--force") for f in flags) or short("f"):
        return "git push forcé : il écraserait l'historique distant."
    if "--mirror" in flags or "--all" in flags:
        return "git push --mirror/--all pousserait toutes les branches, main comprise."
    if "--delete" in flags or "--prune" in flags or short("d"):
        return "git push supprimerait des branches ou étiquettes distantes."
    refspecs = ops[1:]
    for spec in refspecs:
        if spec.startswith("+"):
            return "git push « {} » : le « + » force la mise à jour.".format(spec)
        if spec.startswith(":"):
            return "git push « {} » supprimerait la branche distante.".format(spec)
        dest = spec.split(":", 1)[-1]
        dest = dest[len("refs/heads/"):] if dest.startswith("refs/heads/") else dest
        if dest.lower() in PROTECTED_BRANCHES:
            return ("git push vers {} : on ne pousse jamais directement sur la branche principale. "
                    "Poussez une branche de travail et ouvrez une pull request.".format(dest))
    if refspecs or "--tags" in flags:
        return None
    # « git push » sans branche : c'est la branche courante qui part.
    cwd = ctx.resolve(dirs[-1], seg.cwd) if dirs else seg.cwd
    branch = (fc.run_git(["rev-parse", "--abbrev-ref", "HEAD"], cwd) or "").strip()
    if branch.lower() in PROTECTED_BRANCHES:
        return ("git push depuis la branche {} : on ne pousse jamais directement sur la branche "
                "principale.".format(branch))
    return None


def _git_problem(ctx: fc.Context, seg: fc.Segment) -> Optional[str]:
    if seg.name != "git":
        return None
    sub, rest, dirs, _paths = fc.git_parse(seg.args)
    if sub is None:
        return None
    ops, named = fc.operands(rest, GIT_VALUE_OPTIONS.get(sub, ()))
    flags = set(named)

    def short(letter: str) -> bool:
        return any(fc.short_cluster_has(f, letter) for f in flags)

    if sub == "push":
        return _git_push_problem(ctx, seg, ops, flags, short, dirs)
    if sub == "reset" and "--hard" in flags:
        return "git reset --hard effacerait définitivement les modifications non commitées."
    if sub == "clean" and not ("--dry-run" in flags or short("n")):
        return ("git clean effacerait définitivement les fichiers non suivis (« git clean -n » "
                "montre ce qui serait supprimé).")
    if sub == "branch":
        deleting = "--delete" in flags or short("d")
        forcing = "--force" in flags or short("f")
        if short("D") or (deleting and forcing):
            return "git branch -D supprimerait une branche même si son travail n'est pas fusionné."
    if sub == "checkout":
        if "--force" in flags or short("f"):
            return "git checkout --force écraserait les modifications en cours."
        if "--" in rest or "." in ops:
            return ("git checkout de fichiers écraserait leurs modifications non commitées "
                    "(« git stash » permet de les mettre de côté).")
    if sub == "restore":
        staged = "--staged" in flags or short("S")
        worktree = "--worktree" in flags or short("W")
        if worktree or not staged:
            return ("git restore écraserait les modifications non commitées des fichiers "
                    "(« git stash » permet de les mettre de côté).")
    if sub == "stash" and ops[:1] in (["clear"], ["drop"]):
        return "git stash {} supprimerait définitivement du travail mis de côté.".format(ops[0])
    if sub in ("filter-branch", "filter-repo"):
        return "git {} réécrit tout l'historique du dépôt.".format(sub)
    if sub == "reflog" and ops[:1] in (["expire"], ["delete"]):
        return "git reflog {} supprimerait le filet de sécurité de l'historique.".format(ops[0])
    if sub == "update-ref" and "-d" in flags:
        return "git update-ref -d supprimerait une référence sans vérification."
    if sub == "gc" and any(v in ("now", "all") for v in named.get("--prune", [])):
        return "git gc --prune=now supprimerait définitivement les objets non référencés."
    return None


def _pipe_exec_problem(seg: fc.Segment) -> Optional[str]:
    if fc.executes_stdin(seg):
        return ("du code reçu par un tube serait exécuté sans relecture (« … | {} »). Téléchargez "
                "d'abord le script, relisez-le, puis lancez-le.".format(seg.name))
    if seg.name in ("iex", "invoke-expression") and any(fc.SUBST_PLACEHOLDER in a for a in seg.args):
        return ("Invoke-Expression exécuterait du code produit dynamiquement (téléchargé ou "
                "calculé) : impossible de l'analyser.")
    return None


# =============================================================================================
# Point d'entrée
# =============================================================================================

def segment_problem(ctx: fc.Context, seg: fc.Segment) -> Optional[str]:
    for rule in (_elevation_problem, _disk_problem, _pipe_exec_problem):
        reason = rule(seg)
        if reason:
            return reason
    for ctx_rule in (_removal_problem, _permission_problem, _git_problem):
        reason = ctx_rule(ctx, seg)
        if reason:
            return reason
    return None


def check(event: dict, ctx: fc.Context) -> Optional[str]:
    segments = fc.shell_segments(event, ctx)
    if segments is None:
        return None  # pas un shell : rien à contrôler ici
    command = fc.tool_input(event).get("command", "")
    if FORK_BOMB_RE.search(command):
        return ("Commande bloquée : bombe fork (une fonction qui se relance en boucle), elle "
                "saturerait la machine. " + HINT)
    for seg in segments:
        reason = segment_problem(ctx, seg)
        if reason:
            return "Commande bloquée : « {} ». Raison : {} {}".format(seg.text(), reason, HINT)
    return None


if __name__ == "__main__":
    sys.exit(fc.run_hook(NAME, check))
