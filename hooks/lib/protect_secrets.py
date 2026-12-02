# -*- coding: utf-8 -*-
"""
protect-secrets : hook PreToolUse de project-forge.

Bloque l'accès (lecture, écriture, recherche, copie, envoi…) aux fichiers sensibles :
  - fichiers d'environnement .env, .env.local, .envrc… (les modèles .env.example, .env.sample,
    .env.template et .env.dist restent lisibles : ils ne doivent contenir aucun secret) ;
  - clés et certificats privés : *.pem, *.key, *.p12, *.pfx, *.jks, *.keystore, *.ppk, *.kdbx ;
  - clés SSH privées id_rsa*, id_dsa*, id_ecdsa*, id_ed25519* (les .pub restent lisibles) ;
  - fichiers d'identifiants : credentials.json, client_secret*.json, .netrc, .pgpass,
    .git-credentials, .pypirc, .npmrc, .htpasswd, .vault-token ;
  - dossiers de secrets : .ssh/ (hors *.pub et known_hosts), .gnupg/, .aws/credentials et
    .aws/config, .docker/config.json, .kube/config.

Outils contrôlés : Read, Edit, Write, MultiEdit, NotebookEdit (chemin du fichier), Grep
(chemin et filtre glob), Bash et PowerShell (chaque mot de chaque commande, les cibles de
redirection et l'expansion des jokers). Le chemin réel est aussi vérifié : un lien symbolique
vers un secret est bloqué.

Code 0 : autorisé. Code 2 : bloqué, raison sur stderr. Toute erreur bloque (échec fermé).
"""
from __future__ import annotations

import fnmatch
import glob as globmod
import os
import re
import sys
from typing import Iterable, List, Optional, Tuple

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import forge_common as fc  # noqa: E402

NAME = "protect-secrets"

# Modèles de fichiers d'environnement : versionnés, sans valeur réelle, donc lisibles.
ENV_TEMPLATE_SUFFIXES = (".example", ".sample", ".template", ".dist")
# Extensions de clés, certificats privés et coffres de mots de passe.
KEY_SUFFIXES = (".pem", ".key", ".p12", ".pfx", ".jks", ".keystore", ".ppk", ".kdbx")
# Clés SSH privées (la clé publique associée finit par .pub).
SSH_KEY_RE = re.compile(r"^id_(rsa|dsa|ecdsa|ed25519)(_sk)?")
# Fichiers qui contiennent des identifiants en clair ou des jetons d'accès.
CREDENTIAL_NAMES = frozenset({
    "credentials.json", ".netrc", "_netrc", ".pgpass", ".git-credentials", ".pypirc", ".npmrc",
    ".htpasswd", ".vault-token",
})
# Dossiers entiers de secrets (copier ou archiver le dossier exposerait tout son contenu).
SECRET_DIRS = frozenset({".ssh", ".gnupg", ".aws"})
# Fichiers sensibles reconnus par leur dossier parent.
PARENT_SECRETS = {
    ".aws": frozenset({"credentials", "config"}),
    ".docker": frozenset({"config.json"}),
    ".kube": frozenset({"config"}),
}

# Exemples de noms sensibles : un motif à jokers qui en désigne un (« .en* », « *.pem ») est
# bloqué même si aucun fichier ne correspond encore.
SAMPLE_SECRETS = (".env", ".env.local", ".env.production", ".envrc", "id_rsa", "id_ed25519",
            "server.pem", "private.key", "cert.p12", "cert.pfx", "credentials.json", ".netrc",
            ".git-credentials", ".npmrc", ".pypirc", ".pgpass")

# Paramètres de fichier des outils de Claude Code.
FILE_TOOLS = {"Read": "file_path", "Edit": "file_path", "Write": "file_path",
        "MultiEdit": "file_path", "NotebookEdit": "notebook_path"}


# =============================================================================================
# Reconnaissance d'un secret
# =============================================================================================

def secret_kind(path: str) -> Optional[str]:
    """Type de secret désigné par `path` (nom et dossier parent), ou None."""
    parts = [p for p in path.replace("\\", "/").split("/") if p]
    if not parts:
        return None
    name = parts[-1].lower()
    parent = parts[-2].lower() if len(parts) > 1 else ""
    if name.startswith(".env"):
        if name.endswith(ENV_TEMPLATE_SUFFIXES):
            return None
        return "fichier d'environnement (.env*)"
    if name.endswith(KEY_SUFFIXES):
        return "clé ou certificat privé"
    if SSH_KEY_RE.match(name) and not name.endswith(".pub"):
        return "clé SSH privée"
    if name in CREDENTIAL_NAMES or (name.startswith("client_secret") and name.endswith(".json")):
        return "fichier d'identifiants"
    if name in SECRET_DIRS:
        return "dossier de secrets ({})".format(name)
    if parent == ".ssh" and not (name.endswith(".pub") or name.startswith("known_hosts")):
        return "fichier du dossier .ssh"
    if parent == ".gnupg":
        return "trousseau GnuPG"
    if name in PARENT_SECRETS.get(parent, ()):
        return "fichier d'identifiants ({}/{})".format(parent, name)
    return None


def _pattern_kind(pattern: str) -> Optional[str]:
    """Un motif à jokers qui désigne un nom sensible connu. Les motifs universels (« * »,
    « *.* ») sont jugés sur les fichiers qu'ils trouvent réellement, pas sur des exemples."""
    last = re.split(r"[\\/]", pattern.rstrip("/\\"))[-1]
    if not last or re.fullmatch(r"[*?.]+", last):
        return None
    for sample in SAMPLE_SECRETS:
        if fnmatch.fnmatchcase(sample, last) or fnmatch.fnmatchcase(sample, last.lower()):
            return "motif « {} » qui désigne des fichiers sensibles (ex. {})".format(pattern, sample)
    return None


def _check_literal(ctx: fc.Context, raw: str) -> Optional[str]:
    """Chemin passé à un outil de Claude Code : nom donné puis chemin réel (liens résolus)."""
    kind = secret_kind(raw)
    if kind:
        return "{} : {}".format(raw, kind)
    real = ctx.resolve_literal(raw)
    kind = secret_kind(real)
    if kind:
        return "{} (chemin réel {}) : {}".format(raw, real, kind)
    return None


# =============================================================================================
# Commandes shell
# =============================================================================================

def _candidates(token: str) -> List[str]:
    """Formes d'un mot qui peuvent désigner un fichier : le mot entier, la valeur après « = »
    (--env-file=.env, of=…), les morceaux séparés par « : » (HEAD:.env, hôte:~/.ssh/id_rsa) ou
    par « , » (listes PowerShell)."""
    found = [token]
    if "=" in token:
        found.append(token.split("=", 1)[1])
    for piece in list(found):
        found.extend(p for p in re.split(r"[:,]", piece) if p and p != piece)
    return found


def _glob_matches(ctx: fc.Context, seg: fc.Segment, token: str) -> Iterable[str]:
    """Fichiers réels qu'un joker désignerait (comme le shell : sans fichiers cachés pour « * »)."""
    if seg.cwd is None:
        return []
    expanded = ctx.expand(token, seg.cwd)
    if expanded is None:
        return []
    pattern = ctx.to_native(expanded)
    if not os.path.isabs(pattern):
        pattern = os.path.join(seg.cwd, pattern)
    try:
        return globmod.glob(pattern)[:500]
    except (OSError, ValueError, re.error):
        return []


def _token_problem(ctx: fc.Context, seg: fc.Segment, token: str) -> Optional[str]:
    for cand in _candidates(token):
        kind = secret_kind(cand)
        if kind:
            return "{} : {}".format(cand, kind)
        if fc.has_glob(cand):
            kind = _pattern_kind(cand)
            if kind:
                return kind
            for match in _glob_matches(ctx, seg, cand):
                kind = secret_kind(fc.real_path(match))
                if kind:
                    return "le motif « {} » inclut {} : {}".format(cand, match, kind)
            continue
        path = ctx.resolve(cand, seg.cwd)
        if path is not None:
            kind = secret_kind(path)
            if kind:
                return "{} (chemin réel {}) : {}".format(cand, path, kind)
    return None


# Commandes qui affichent leurs arguments sans ouvrir de fichier : « echo .env >> .gitignore »
# protège un secret, il ne le lit pas. Leurs arguments sont ignorés, SAUF si leur sortie devient
# un argument d'une autre commande : « cat $(echo .env) », « echo .env | xargs cat ».
# Les cibles de redirection restent toujours contrôlées (« echo x > .env »).
TEXT_ONLY = frozenset({"echo", "printf", "write-output", "write-host"})


def _segment_words(seg: fc.Segment, text_only: bool = False) -> List[str]:
    targets = [target for op, target in seg.redirects if not fc.is_fd_dup(op, target)]
    words = targets if text_only else list(seg.argv) + targets
    return [w for w in words if w and not fc.is_device(w)]


def _is_text_only(segments: List[fc.Segment], index: int) -> bool:
    seg = segments[index]
    if seg.name not in TEXT_ONLY or seg.nested:
        return False  # « $(echo .env) » : le texte devient un argument
    following = segments[index + 1] if index + 1 < len(segments) else None
    return not (following is not None and following.piped)  # « echo .env | xargs cat »


def _shell_problem(ctx: fc.Context, segments: List[fc.Segment]) -> Optional[Tuple[fc.Segment, str]]:
    for index, seg in enumerate(segments):
        for word in _segment_words(seg, _is_text_only(segments, index)):
            reason = _token_problem(ctx, seg, word)
            if reason:
                return seg, reason
    return None


# =============================================================================================
# Point d'entrée
# =============================================================================================

ADVICE = ("Les secrets ne doivent jamais passer par Claude : demandez à l'utilisateur la valeur "
        "utile (sans le secret) ou utilisez le fichier modèle (.env.example).")


def check(event: dict, ctx: fc.Context) -> Optional[str]:
    tool = event.get("tool_name")
    data = fc.tool_input(event)
    key = FILE_TOOLS.get(tool)
    if key is not None:
        raw = data.get(key)
        if not isinstance(raw, str) or not raw:
            raise fc.HookError("chemin de fichier absent ({})".format(key))
        reason = _check_literal(ctx, raw)
        if reason:
            return "Accès bloqué ({}) à un fichier sensible : {}. {}".format(tool, reason, ADVICE)
        return None
    if tool == "Grep":
        path = data.get("path")
        if isinstance(path, str) and path:
            reason = _check_literal(ctx, path)
            if reason:
                return "Recherche bloquée dans un fichier sensible : {}. {}".format(reason, ADVICE)
        pattern = data.get("glob")
        if isinstance(pattern, str) and pattern:
            reason = secret_kind(pattern) or _pattern_kind(pattern)
            if reason:
                return "Recherche bloquée (glob « {} ») : {}. {}".format(pattern, reason, ADVICE)
        return None
    segments = fc.shell_segments(event, ctx)
    if segments is None:
        return None  # autre outil : rien à contrôler ici
    found = _shell_problem(ctx, segments)
    if found:
        seg, reason = found
        return "Commande bloquée : « {} » accède à un fichier sensible — {}. {}".format(
            seg.text(), reason, ADVICE)
    return None


if __name__ == "__main__":
    sys.exit(fc.run_hook(NAME, check))
