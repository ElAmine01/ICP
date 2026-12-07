# -*- coding: utf-8 -*-
"""
confine-to-project : hook PreToolUse de project-forge.

Bloque toute écriture, création, suppression ou déplacement hors du dossier du projet.
Les dossiers temporaires du système restent autorisés. Dans le projet, les écritures
directes dans .git/ sont bloquées : c'est le domaine de git (un fichier .git/hooks/* serait
exécuté au prochain commit). Sont aussi protégés .claude/hooks/ (hooks de sécurité copiés)
et .claude/forge-quarantine/ (skills externes en quarantaine, v0.4), ainsi que
.claude/forge-journal/ (journal des actions sensibles, v0.5 : seuls les hooks y écrivent).

Outils contrôlés :
  - Write, Edit, MultiEdit, NotebookEdit : le chemin du fichier (chemin réel, liens résolus) ;
  - Bash et PowerShell : redirections (>, >>, &>…), commandes qui écrivent (rm, mv, cp, ln,
    touch, mkdir, tee, chmod, sed -i, dd, curl -o, wget, tar -x, unzip, git clone…, et les
    cmdlets Set-Content, Out-File, New-Item, Remove-Item, Copy-Item, Move-Item…), installations
    globales (npm -g, pip --user).
Une cible impossible à déterminer (variable inconnue, cd vers un dossier inconnu, xargs) est
bloquée.

Code 0 : autorisé. Code 2 : bloqué, raison sur stderr. Toute erreur bloque (échec fermé).
"""
from __future__ import annotations

import os
import re
import sys
from typing import List, Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import forge_common as fc  # noqa: E402

NAME = "confine-to-project"

FILE_TOOLS = {"Write": "file_path", "Edit": "file_path", "MultiEdit": "file_path",
        "NotebookEdit": "notebook_path"}


class Blocked(Exception):
    """Écriture interdite quel que soit le chemin (installation globale…)."""


class Unknown(Exception):
    """Les cibles de l'écriture ne peuvent pas être déterminées."""


# =============================================================================================
# Commandes POSIX : quels mots désignent des fichiers écrits ?
# =============================================================================================

# Commandes dont tous les opérandes sont modifiés ; options qui prennent une valeur.
ALL_OPERANDS = {
    "rm": (), "rmdir": (), "unlink": (), "shred": ("-n", "--iterations", "-s", "--size"),
    "touch": ("-d", "-t", "-r", "--date", "--reference"), "mkdir": ("-m", "--mode", "--context"),
    "mkfifo": ("-m", "--mode"), "truncate": ("-s", "--size", "-r", "--reference"), "tee": (),
}
# Copies et déplacements : la destination est l'option -t ou le dernier opérande.
COPY_LIKE = {
    "cp": ("-t", "--target-directory", "-S", "--suffix"),
    "mv": ("-t", "--target-directory", "-S", "--suffix"),
    "ln": ("-t", "--target-directory", "-S", "--suffix"),
    "install": ("-t", "--target-directory", "-m", "--mode", "-o", "--owner", "-g", "--group",
            "-S", "--suffix"),
    "rsync": ("-e", "--rsh", "--exclude", "--include", "--filter", "-f", "--files-from",
            "--exclude-from", "--include-from", "--log-file", "--rsync-path", "--chmod", "--chown"),
    "scp": ("-P", "-i", "-o", "-F", "-c", "-l", "-J", "-S"),
}
CURL_VALUE_OPTIONS = ("-o", "--output", "--output-dir", "-d", "--data", "--data-raw",
        "--data-binary", "-H", "--header", "-X", "--request", "-u", "--user", "-A",
        "--user-agent", "-e", "--referer", "-b", "--cookie", "-c", "--cookie-jar", "-T",
        "--upload-file", "-F", "--form", "-x", "--proxy", "-w", "--write-out", "-m",
        "--max-time", "--connect-timeout", "-K", "--config", "--retry", "-r", "--range", "-D",
        "--dump-header", "--trace", "--trace-ascii", "--stderr", "--cacert", "--cert", "--key",
        "-E")
WGET_VALUE_OPTIONS = ("-O", "--output-document", "-P", "--directory-prefix", "-o",
        "--output-file", "-a", "--append-output", "-U", "--user-agent", "--header", "-e",
        "--execute", "-i", "--input-file", "-t", "--tries", "-T", "--timeout", "--user",
        "--password", "-Q", "--quota", "-l", "--level")
# Sous-commandes git qui écrivent dans le dépôt visé par -C, --git-dir ou --work-tree.
GIT_WRITING = frozenset({
    "add", "am", "apply", "checkout", "cherry-pick", "clean", "clone", "commit", "fetch", "gc",
    "init", "merge", "mv", "pull", "rebase", "reset", "restore", "revert", "rm", "stash",
    "switch", "tag", "branch", "worktree", "submodule", "notes", "prune", "repack", "update-ref",
})
GIT_CONFIG_WRITES = frozenset({"--unset", "--unset-all", "--add", "--replace-all", "--edit",
        "-e", "--rename-section", "--remove-section"})
NPM_LIKE = frozenset({"npm", "pnpm", "yarn", "bun"})
NPM_WRITING = frozenset({"install", "i", "add", "uninstall", "remove", "rm", "un", "link",
        "update", "up", "upgrade"})


def _remote(token: str) -> bool:
    """« hôte:chemin » ou « user@hôte:chemin » (scp, rsync) : pas un fichier local."""
    return (":" in token and not re.match(r"^[A-Za-z]:([\\/]|$)", token)
            and not token.startswith(("/", ".", "~")))


def _copy_targets(name: str, args: List[str]) -> List[str]:
    ops, named = fc.operands(args, COPY_LIKE[name])
    target_dir = named.get("-t", []) + named.get("--target-directory", [])
    if target_dir:
        dest, sources = target_dir, ops
    elif name == "ln" and len(ops) == 1:
        dest, sources = ["."], ops  # le lien est créé dans le dossier courant
    elif ops:
        dest, sources = ops[-1:], ops[:-1]
    else:
        dest, sources = [], []
    targets = [d for d in dest if not _remote(d)]
    if name == "mv" or (name == "rsync" and "--remove-source-files" in named):
        targets += [s for s in sources if not _remote(s)]  # supprimés de leur emplacement
    if name == "rsync":
        targets += named.get("--log-file", [])
    return targets


def _in_place_targets(name: str, args: List[str]) -> List[str]:
    """sed -i et perl -i modifient les fichiers donnés après le script."""
    if name == "sed":
        ops, named = fc.operands(args, ("-e", "--expression", "-f", "--file", "-l", "--line-length"))
        in_place = any(k.startswith("--in-place") or (k.startswith("-") and not k.startswith("--")
                and "i" in k[1:]) for k in named)
        scripted = any(k in named for k in ("-e", "--expression", "-f", "--file"))
    else:
        ops, named = fc.operands(args, ("-e", "-E", "-M", "-m"))
        in_place = any(k.startswith("-") and not k.startswith("--") and "i" in k[1:] for k in named)
        scripted = "-e" in named or "-E" in named
    if not in_place:
        return []
    return ops if scripted else ops[1:]


def _curl_targets(args: List[str]) -> List[str]:
    ops, named = fc.operands(args, CURL_VALUE_OPTIONS)
    targets = []
    for key in ("-o", "--output", "-c", "--cookie-jar", "-D", "--dump-header", "--trace",
            "--trace-ascii", "--stderr", "--output-dir"):
        targets += named.get(key, [])
    remote_name = any(k in ("--remote-name", "--remote-name-all") or fc.short_cluster_has(k, "O")
            for k in named)
    if remote_name and not named.get("--output-dir"):
        targets.append(".")
    return [t for t in targets if t and t != "-"]


def _wget_targets(args: List[str]) -> List[str]:
    ops, named = fc.operands(args, WGET_VALUE_OPTIONS)
    targets = []
    for key in ("-O", "--output-document", "-o", "--output-file", "-a", "--append-output"):
        targets += named.get(key, [])
    prefix = named.get("-P", []) + named.get("--directory-prefix", [])
    if not (named.get("-O") or named.get("--output-document")):
        targets += prefix or ["."]
    return [t for t in targets if t and t != "-"]


def _tar_targets(args: List[str]) -> List[str]:
    ops, named = fc.operands(args, ("-f", "--file", "-C", "--directory", "-T", "--files-from",
            "-X", "--exclude-from"))
    letters = "".join(k[1:] for k in named if k.startswith("-") and not k.startswith("--"))
    old_style = bool(args) and not args[0].startswith("-")
    if old_style:
        letters += args[0]
    extract = "x" in letters or "--extract" in named or "--get" in named
    create = any(c in letters for c in "cru") or any(
        k in named for k in ("--create", "--append", "--update"))
    targets = []
    if extract:
        targets += named.get("-C", []) + named.get("--directory", []) or ["."]
    if create:
        archive = named.get("-f", []) + named.get("--file", [])
        if old_style and "f" in args[0] and len(args) > 1:
            archive.append(args[1])
        targets += archive
    return [t for t in targets if t and t != "-"]


def _unzip_targets(args: List[str]) -> List[str]:
    ops, named = fc.operands(args, ("-d", "-x"))
    if any(k in named for k in ("-l", "-t", "-v", "-Z", "-p", "-z")):
        return []  # lecture seule (liste, test, affichage)
    return named.get("-d", []) or ["."]


def _git_targets(args: List[str]) -> List[str]:
    sub, rest, dirs, paths = fc.git_parse(args)
    targets = []
    if sub in GIT_WRITING:
        targets += dirs + paths
    ops, named = fc.operands(rest, ("-b", "--branch", "-o", "--origin", "--depth",
            "--reference", "-c", "--config", "--template", "--separate-git-dir", "-u",
            "--upload-pack", "-j", "--jobs", "--filter", "--shallow-since", "--shallow-exclude",
            "--output", "--format", "--prefix", "--remote"))
    if sub == "clone":
        targets += ops[1:2] or ["."]
        targets += named.get("--separate-git-dir", [])
    elif sub == "init":
        targets += ops[:1] or ["."]
        targets += named.get("--separate-git-dir", [])
    elif sub == "worktree" and ops[:1] == ["add"]:
        targets += ops[1:2]
    elif sub == "archive":
        targets += named.get("-o", []) + named.get("--output", [])
    elif sub == "config" and any(k in named for k in ("--global", "--system")):
        writes = len(ops) >= 2 or any(k in GIT_CONFIG_WRITES for k in named)
        if writes:
            raise Blocked("git config --global/--system modifierait la configuration git de "
                    "l'utilisateur ou du système, hors du projet.")
    return targets


def _package_targets(name: str, args: List[str]) -> List[str]:
    if name in NPM_LIKE:
        ops, named = fc.operands(args)
        global_flag = any(k in ("-g", "--global") for k in named) or "global" in named.get("--location", [])
        global_flag = global_flag or (name == "yarn" and ops[:1] == ["global"])
        writing = any(op in NPM_WRITING for op in ops[:2])
        if global_flag and writing:
            raise Blocked("{} en mode global écrirait dans les dossiers du système ou de "
                    "l'utilisateur, hors du projet. Installez la dépendance dans le projet.".format(name))
        return []
    ops, named = fc.operands(args, ("-t", "--target", "--prefix", "--root", "-r",
            "--requirement", "-c", "--constraint", "-e", "--editable", "-i", "--index-url"))
    if "--user" in named:
        raise Blocked("pip --user installerait dans le dossier personnel, hors du projet. "
                "Utilisez un environnement virtuel dans le projet.")
    return named.get("-t", []) + named.get("--target", []) + named.get("--prefix", []) + \
        named.get("--root", [])


def _posix_targets(seg: fc.Segment) -> List[str]:
    name, args = seg.name, seg.args
    if name in ALL_OPERANDS:
        return fc.operands(args, ALL_OPERANDS[name])[0]
    if name in ("chmod", "chown", "chgrp"):
        ops, named = fc.operands(args, ("--reference",))
        return ops if "--reference" in named else ops[1:]
    if name in COPY_LIKE:
        return _copy_targets(name, args)
    if name == "dd":
        return [a[3:] for a in args if a.startswith("of=")]
    if name in ("sed", "perl"):
        return _in_place_targets(name, args)
    if name == "curl":
        return _curl_targets(args)
    if name == "wget":
        return _wget_targets(args)
    if name in ("tar", "bsdtar"):
        return _tar_targets(args)
    if name == "unzip":
        return _unzip_targets(args)
    if name == "git":
        return _git_targets(args)
    if name in NPM_LIKE or name in ("pip", "pip3"):
        return _package_targets(name, args)
    if name == "find":
        starts, expression = fc.split_find_args(args)
        targets = list(starts or ["."]) if "-delete" in expression else []
        for i, word in enumerate(expression[:-1]):
            if word in ("-fprint", "-fprint0", "-fprintf", "-fls"):
                targets.append(expression[i + 1])
        return targets
    return []


# =============================================================================================
# PowerShell et cmd.exe
# =============================================================================================

PS_VALUE_NAMES = ("path", "literalpath", "filepath", "destination", "destinationpath", "value",
        "name", "itemtype", "encoding", "outfile", "newname", "target", "filter", "include",
        "exclude", "credential", "stream", "inputobject", "delimiter", "method", "uri", "body",
        "headers", "contenttype", "useragent", "compressionlevel", "width", "erroraction")
# cmdlet ou commande -> (paramètres nommés écrits, positionnels écrits : liste d'indices ou "all")
PS_WRITERS = {
    "set-content": (("path", "literalpath"), [0]), "sc": (("path", "literalpath"), [0]),
    "add-content": (("path", "literalpath"), [0]), "ac": (("path", "literalpath"), [0]),
    "clear-content": (("path", "literalpath"), "all"), "clc": (("path", "literalpath"), "all"),
    "out-file": (("filepath", "literalpath"), [0]),
    "tee-object": (("filepath", "literalpath"), [0]), "tee": (("filepath", "literalpath"), [0]),
    "new-item": (("path",), [0]), "ni": (("path",), [0]),
    "mkdir": (("path",), "all"), "md": (("path",), "all"),
    "remove-item": (("path", "literalpath"), "all"), "ri": (("path", "literalpath"), "all"),
    "rm": (("path", "literalpath"), "all"), "del": (("path", "literalpath"), "all"),
    "erase": (("path", "literalpath"), "all"), "rd": (("path", "literalpath"), "all"),
    "rmdir": (("path", "literalpath"), "all"),
    "move-item": (("path", "literalpath", "destination"), "all"),
    "mi": (("path", "literalpath", "destination"), "all"),
    "move": (("path", "literalpath", "destination"), "all"),
    "mv": (("path", "literalpath", "destination"), "all"),
    "copy-item": (("destination",), [1]), "cpi": (("destination",), [1]),
    "copy": (("destination",), [1]), "cp": (("destination",), [1]),
    "xcopy": ((), [1]), "robocopy": ((), [1]),
    "rename-item": (("path", "literalpath"), [0]), "ren": (("path", "literalpath"), [0]),
    "rni": (("path", "literalpath"), [0]), "rename": (("path", "literalpath"), [0]),
    "export-csv": (("path", "literalpath"), [0]), "epcsv": (("path", "literalpath"), [0]),
    "export-clixml": (("path", "literalpath"), [0]),
    "expand-archive": (("destinationpath",), [1]), "compress-archive": (("destinationpath",), [1]),
    "invoke-webrequest": (("outfile",), []), "iwr": (("outfile",), []),
    "invoke-restmethod": (("outfile",), []), "irm": (("outfile",), []),
    "curl": (("outfile",), []), "wget": (("outfile",), []),
    "start-bitstransfer": (("destination",), [1]),
    "set-acl": (("path", "literalpath"), [0]),
}
# Copie cmd.exe avec une seule source : la destination est le dossier courant.
PS_DEFAULT_DEST = frozenset({"copy-item", "cpi", "copy", "cp", "xcopy", "robocopy",
        "expand-archive"})


def _ps_targets(seg: fc.Segment) -> List[str]:
    spec = PS_WRITERS.get(seg.name)
    if spec is None:
        return []
    params, positions = spec
    named, positionals = fc.ps_params(seg.args, PS_VALUE_NAMES)
    targets = []
    for param in params:
        targets += named.get(param, [])
    if positions == "all":
        targets += positionals
    else:
        targets += [positionals[i] for i in positions if i < len(positionals)]
        if seg.name in PS_DEFAULT_DEST and len(positionals) == 1 and not named.get("destination") \
                and not named.get("destinationpath"):
            targets.append(".")
    if seg.name in ("new-item", "ni"):
        for name in named.get("name", []):
            bases = named.get("path", []) or positionals[:1] or ["."]
            targets += [base.rstrip("/\\") + "/" + name for base in bases]
    return targets


# =============================================================================================
# Décision
# =============================================================================================

def segment_targets(seg: fc.Segment) -> List[str]:
    """Mots désignant ce que la commande écrirait. Lève Unknown ou Blocked."""
    targets = [t for op, t in seg.redirects
            if op in fc.WRITE_REDIRECT_OPS and not fc.is_fd_dup(op, t)]
    if seg.shell == "powershell":
        command_targets = _ps_targets(seg)
        known = seg.name in PS_WRITERS
    else:
        command_targets = _posix_targets(seg)
        known = bool(command_targets) or seg.name in ALL_OPERANDS or seg.name in COPY_LIKE
    if seg.via_xargs and known:
        raise Unknown("les fichiers visés par {} viennent de l'entrée standard (xargs)".format(seg.name))
    return targets + command_targets


def path_problem(ctx: fc.Context, path: str) -> Optional[str]:
    """Raison d'interdire l'écriture à `path` (chemin réel), ou None."""
    if ctx.in_temp(path):
        return None
    if not ctx.in_project(path):
        return "{} est hors du projet".format(path)
    if fc.is_within(path, os.path.join(ctx.project_dir, ".git")):
        return "{} est dans .git (réservé à git ; un hook git y serait exécuté)".format(path)
    if fc.is_within(path, os.path.join(ctx.project_dir, ".claude", "hooks")):
        # Les hooks de sécurité installés dans le projet ne doivent pas pouvoir être affaiblis
        # par Claude : seul « forge_tool.py install-hooks » les écrit (copie exacte du plugin).
        return ("{} est dans .claude/hooks (hooks de sécurité du projet ; pour les mettre à "
"jour : forge_tool.py install-hooks)".format(path))
    if fc.is_within(path, os.path.join(ctx.project_dir, ".claude", "forge-quarantine")):
        # Skills externes en quarantaine (v0.4) : seul scripts/forge_quarantine.py y écrit, pour
        # que le scanner analyse exactement ce qui a été récupéré au commit figé.
        return ("{} est dans .claude/forge-quarantine (skills externes en quarantaine ; seul "
            "scripts/forge_quarantine.py y écrit : fetch, clean)".format(path))
    if fc.is_within(path, os.path.join(ctx.project_dir, ".claude", "forge-journal")):
        # Journal des actions sensibles (v0.5) : seuls les hooks y écrivent (forge_common,
        # section 5), pour que Claude ne puisse ni effacer ni réécrire la trace.
        return ("{} est dans .claude/forge-journal (journal des actions sensibles ; seuls les "
            "hooks de project-forge y écrivent)".format(path))
    return None


def _allowed_zone(ctx: fc.Context) -> str:
    return "Zone autorisée : le projet ({}) et les dossiers temporaires ({}).".format(
        ctx.project_dir, ctx.temp_summary())


def _shell_problem(ctx: fc.Context, seg: fc.Segment) -> Optional[str]:
    try:
        targets = segment_targets(seg)
    except Blocked as exc:
        return str(exc)
    except Unknown as exc:
        return "cible indéterminable : {}".format(exc)
    for token in targets:
        if fc.is_device(token) or fc.unquote(token) in ("/dev/null", "/dev/stdout", "/dev/stderr"):
            continue
        path = ctx.resolve(token, seg.cwd)
        if path is None:
            return ("cible indéterminable : « {} » (variable inconnue ou dossier courant "
                    "inconnu après un cd)".format(token))
        reason = path_problem(ctx, path)
        if reason:
            detail = fc.describe_path(path)
            return "« {} » : {}{}".format(token, reason, " — " + detail if detail else "")
    return None


def check(event: dict, ctx: fc.Context) -> Optional[str]:
    tool = event.get("tool_name")
    key = FILE_TOOLS.get(tool)
    if key is not None:
        raw = fc.tool_input(event).get(key)
        if not isinstance(raw, str) or not raw:
            raise fc.HookError("chemin de fichier absent ({})".format(key))
        path = ctx.resolve_literal(raw)
        reason = path_problem(ctx, path)
        if reason:
            return "Écriture bloquée ({} « {} ») : {}. {}".format(tool, raw, reason, _allowed_zone(ctx))
        return None
    segments = fc.shell_segments(event, ctx)
    if segments is None:
        return None  # outil sans écriture : rien à contrôler ici
    for seg in segments:
        reason = _shell_problem(ctx, seg)
        if reason:
            return "Écriture bloquée : « {} » — {}. {}".format(seg.text(), reason, _allowed_zone(ctx))
    return None


if __name__ == "__main__":
    sys.exit(fc.run_hook(NAME, check))
