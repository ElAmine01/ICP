#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
forge_quarantine : récupération et analyse déterministes d'une pièce externe (v0.4 ; v0.6 : types).

Python standard (3.8+) et git. Lancé par l'orchestrateur (skill research) via Bash. Aucune de ces
opérations ne dépend d'un modèle de langage : un texte hostile ne peut pas les convaincre.

Sous-commandes :
  fetch  récupère la pièce <path> d'un dépôt HTTPS au commit figé, sans copie de travail
  (les objets git sont lus un par un) : un dossier contenant SKILL.md pour un skill, un
  seul fichier .md pour un agent, une règle ou une méthode (--kind, v0.6). Il l'écrit dans
         <projet>/.claude/forge-quarantine/<id>/files/ avec manifest.json et son empreinte ;
  scan   analyse le dossier en quarantaine, écrit scan.json ; verdict OK ou BLOQUÉ ;
  clean  supprime le dossier en quarantaine d'un skill ;
  resolve  donne le SHA complet du commit de HEAD ou d'une branche (git ls-remote isolé), pour
  figer un commit sans le recopier depuis une page web.

Usage :
  forge_quarantine.py resolve --repository https://… [--ref HEAD|<branche>]
  forge_quarantine.py fetch --project P --id <catalogue>/<skill> --repository https://… \
       --commit <sha de 40 caractères> --path <dossier ou fichier .md> [--sha256 <empreinte>]
       [--kind skill|agent|rule|methode]
  forge_quarantine.py scan  --project P --id <catalogue>/<skill>
  forge_quarantine.py clean --project P --id <catalogue>/<skill>

Codes de sortie : 0 = fait / verdict OK ; 1 = refusé (empreinte différente, limite dépassée,
fichier interdit, verdict BLOQUÉ) ; 2 = erreur d'utilisation ou de récupération.

Empreinte d'une pièce : SHA-256 de la liste triée des lignes « <sha256 du fichier>  <chemin> »,
octets exacts du dépôt (aucune conversion des fins de ligne). Pour une pièce d'un seul fichier,
le chemin est son nom de fichier.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import unicodedata
from typing import Dict, Optional, Tuple

TOOL = "forge-quarantine/1"
QUARANTINE = (".claude", "forge-quarantine")
MAX_FILES = 64
MAX_FILE_BYTES = 256 * 1024
MAX_TOTAL_BYTES = 1024 * 1024
GIT_TIMEOUT = 180
# HEAD ou nom de branche simple (pas d'option, pas de motif, pas de « .. »).
REF_RE = re.compile(r"^(HEAD|[A-Za-z0-9_][A-Za-z0-9._/-]{0,99})$")
BLOCKING = "bloquant"
WATCH = "à surveiller"

ID_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{0,63}(?:/[a-z0-9][a-z0-9._-]{0,63})?$")
COMMIT_RE = re.compile(r"^[0-9a-f]{40}$")
# Types de pièce de texte (v0.6). Un skill est un dossier contenant SKILL.md ; un agent, une
# règle ou une méthode est un seul fichier Markdown. Les serveurs MCP (programmes) attendent la v0.7.
KINDS = ("skill", "agent", "rule", "methode")
FILE_KINDS = ("agent", "rule", "methode")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
LABEL = r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
URL_RE = re.compile(r"^https://" + LABEL + r"(?:\." + LABEL + r")+(?::[0-9]{1,5})?((?:/[A-Za-z0-9._~-]+)+)/?$")
SEGMENT_RE = re.compile(r"^[A-Za-z0-9._+@-]+$")
RESERVED_RE = re.compile(r"^(?:con|prn|aux|nul|com[0-9]|lpt[0-9])(?:\..*)?$", re.IGNORECASE)


class ForgeError(Exception):
    """Erreur d'utilisation ou de récupération (code 2)."""


class Refused(Exception):
    """Refus de sécurité : empreinte différente, limite dépassée, fichier interdit (code 1)."""


# =============================================================================================
# Outils
# =============================================================================================

def now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat()


def read_json(path: str):
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return None


def write_json(path: str, data) -> None:
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def remove_tree(path: str) -> None:
    """Suppression récursive ; sous Windows, les fichiers de git sont en lecture seule."""
    def retry(function, target, _info):
        os.chmod(target, stat.S_IWRITE)
        function(target)
    if not os.path.isdir(path):
        return
    if sys.version_info >= (3, 12):
        shutil.rmtree(path, onexc=retry)
    else:
        shutil.rmtree(path, onerror=retry)


def is_safe_rel(path: str) -> bool:
    """Chemin relatif POSIX utilisable tel quel sous Linux, macOS et Windows."""
    if not path or len(path) > 300:
        return False
    for part in path.split("/"):
        if (part in (".", "..") or not SEGMENT_RE.match(part) or part.endswith(".")
                or part.casefold() == ".git" or RESERVED_RE.match(part)):
            return False
    return True


def tree_digest(files: Dict[str, bytes]) -> str:
    lines = "".join("{}  {}\n".format(hashlib.sha256(data).hexdigest(), rel)
            for rel, data in sorted(files.items()))
    return hashlib.sha256(lines.encode("utf-8")).hexdigest()


def project_dir(path: str) -> str:
    real = os.path.realpath(path)
    if not os.path.isdir(real):
        raise ForgeError("dossier du projet introuvable : {}".format(path))
    return real


def quarantine_root(project: str) -> str:
    root = os.path.join(project, *QUARANTINE)
    if not os.path.realpath(root).startswith(os.path.realpath(project) + os.sep):
        raise ForgeError("la quarantaine sort du projet (lien symbolique ?) : {}".format(root))
    return root


def quarantine_dir(project: str, ident: str) -> str:
    if not ID_RE.match(ident or ""):
        raise ForgeError("identifiant invalide (attendu : <catalogue>/<skill>, en minuscules) : {!r}".format(ident))
    return os.path.join(quarantine_root(project), ident.replace("/", "--"))


def check_repository(repository: str, allow_local: bool = False) -> None:
    """URL du dépôt : HTTPS, sans identifiants, paramètres, fragment ni segment « . » ou « .. »."""
    if allow_local and (repository or "").startswith("file://"):
        return
    match = URL_RE.match(repository or "")
    if not match or any(part in (".", "..") for part in match.group(1).split("/")):
        raise ForgeError("dépôt invalide : URL HTTPS attendue, sans identifiants, paramètres ni fragment : "
                "{!r}".format(repository))


def check_entry(ident: str, repository: str, commit: str, path: str, allow_local: bool = False,
        kind: str = "skill") -> None:
    """Contrôle l'entrée AVANT tout accès réseau."""
    if kind not in KINDS:
        raise ForgeError("type de pièce inconnu : {!r} (attendu : {})".format(kind, ", ".join(KINDS)))
    if kind in FILE_KINDS and not (path or "").casefold().endswith(".md"):
        raise ForgeError("un(e) {} est un seul fichier .md : {!r}".format(kind, path))
    if not ID_RE.match(ident or ""):
        raise ForgeError("identifiant invalide (attendu : <catalogue>/<skill>, en minuscules) : {!r}".format(ident))
    if not COMMIT_RE.match(commit or ""):
        raise ForgeError("commit invalide : SHA complet de 40 caractères hexadécimaux attendu, "
                "jamais une branche ni un tag")
    if not is_safe_rel(path or ""):
        raise ForgeError("chemin invalide dans le dépôt : {!r}".format(path))
    check_repository(repository, allow_local)


# =============================================================================================
# Récupération
# =============================================================================================

class Git:
    """git isolé : dépôt nu temporaire, sans configuration globale, sans hooks, sans invite."""
    
    def __init__(self, allow_local: bool = False):
        self.tmp = tempfile.mkdtemp(prefix="forge-fetch-")
        self.repo = os.path.join(self.tmp, "repo.git")
        empty = os.path.join(self.tmp, "empty")
        os.makedirs(empty)
        # Ni GIT_DIR hérité, ni ~/.gitconfig (un « insteadOf » pourrait rediriger l'URL).
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env.update({"GIT_TERMINAL_PROMPT": "0", "HOME": self.tmp, "XDG_CONFIG_HOME": self.tmp,
                "GIT_CONFIG_GLOBAL": os.path.join(empty, "gitconfig"), "LC_ALL": "C"})
        self.config = ["-c", "core.hooksPath=" + empty, "-c", "credential.helper=",
                "-c", "protocol.allow=never", "-c", "protocol.https.allow=always",
                "-c", "http.followRedirects=false", "-c", "transfer.fsckObjects=true",
                "-c", "core.fsmonitor=false"]
        if allow_local:
            self.config += ["-c", "protocol.file.allow=always"]
        try:
            self.run("init", "--quiet", "--bare", "--template=" + empty, self.repo)
        except ForgeError:
            self.close()
            raise
    
    def run(self, *args: str) -> bytes:
        command = ["git"] + self.config + list(args)
        try:
            done = subprocess.run(command, cwd=self.tmp, env=self.env, stdin=subprocess.DEVNULL,
                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=GIT_TIMEOUT)
        except FileNotFoundError:
            raise ForgeError("git est introuvable")
        except subprocess.TimeoutExpired:
            raise ForgeError("git : délai dépassé ({} s)".format(GIT_TIMEOUT))
        if done.returncode != 0:
            lines = done.stderr.decode("utf-8", "replace").strip().splitlines()
            step = next((a for a in args if not a.startswith("-")), "?")
            raise ForgeError("git {} a échoué : {}".format(step, lines[-1] if lines else done.returncode))
        return done.stdout
    
    def in_repo(self, *args: str) -> bytes:
        return self.run("--git-dir=" + self.repo, *args)
    
    def close(self) -> None:
        remove_tree(self.tmp)


def read_tree(git: Git, commit: str, path: str, kind: str = "skill") -> Dict[str, Tuple[bytes, bool]]:
    """Fichiers de <path> au commit : {chemin relatif : (octets, exécutable)}. Refus au moindre doute.

    Skill : le dossier <path>, chemins relatifs à lui. Agent, règle, méthode : le seul fichier <path>,
    sous son nom de fichier.
    """
    single = kind in FILE_KINDS
    resolved = git.in_repo("rev-parse", "--verify", "--quiet", commit + "^{commit}")
    if resolved.decode("ascii", "replace").strip() != commit:
        raise Refused("le commit récupéré ne correspond pas au commit demandé")
    listing = git.in_repo("ls-tree", "-r", "-l", "-z", "--full-tree", commit)
    prefix = path + "/"
    files = {}
    seen = set()
    total = 0
    for record in listing.split(b"\0"):
        if not record:
            continue
        meta, _, raw_name = record.partition(b"\t")
        name = raw_name.decode("utf-8", "replace")
        if name == path and not single:
            raise Refused("le chemin désigne un fichier : un skill est un dossier contenant SKILL.md")
        if single and name.startswith(prefix):
            raise Refused("le chemin désigne un dossier : un(e) {} est un seul fichier .md".format(kind))
        wanted = name == path if single else name.startswith(prefix)
        if not wanted:
            continue
        mode, objtype, oid, size = meta.decode("ascii", "replace").split()
        rel = name.rsplit("/", 1)[-1] if single else name[len(prefix):]
        if not is_safe_rel(rel):
            raise Refused("nom de fichier refusé : {}".format(ascii(rel)))
        if mode not in ("100644", "100755") or objtype != "blob":
            raise Refused("type interdit dans la pièce (lien symbolique ou sous-module) : {}".format(rel))
        if rel.casefold() in seen:
            raise Refused("deux fichiers ne diffèrent que par la casse : {}".format(rel))
        seen.add(rel.casefold())
        if len(seen) > MAX_FILES:
            raise Refused("trop de fichiers (maximum {})".format(MAX_FILES))
        length = int(size)
        if length > MAX_FILE_BYTES:
            raise Refused("fichier trop gros ({} octets, maximum {}) : {}".format(length, MAX_FILE_BYTES, rel))
        total += length
        if total > MAX_TOTAL_BYTES:
            raise Refused("skill trop volumineux (maximum {} octets)".format(MAX_TOTAL_BYTES))
        data = git.in_repo("cat-file", "blob", oid)
        if len(data) != length:
            raise Refused("taille inattendue : {}".format(rel))
        files[rel] = (data, mode == "100755")
    if not files:
        raise Refused("aucun fichier à ce chemin au commit indiqué")
    return files


def store(project: str, ident: str, source: dict, files: Dict[str, Tuple[bytes, bool]]) -> dict:
    """Écrit les fichiers en quarantaine avec manifest.json ; refuse si le dossier existe déjà."""
    target = quarantine_dir(project, ident)
    if os.path.lexists(target):
        raise ForgeError("déjà en quarantaine : {} (lancez d'abord : clean --id {})".format(target, ident))
    root = os.path.dirname(target)
    os.makedirs(root, exist_ok=True)
    ignore = os.path.join(root, ".gitignore")
    if not os.path.exists(ignore):
        with open(ignore, "w", encoding="utf-8", newline="\n") as handle:
            handle.write("# Quarantaine de project-forge : jamais versionnée.\n*\n")
    base = os.path.join(target, "files")
    for rel, (data, _executable) in sorted(files.items()):
        full = os.path.join(base, *rel.split("/"))
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "xb") as handle:
            handle.write(data)
    manifest = dict(source)
    manifest.update({
        "id": ident,
        "tool": TOOL,
        "fetchedAt": now(),
        "sha256": tree_digest({rel: data for rel, (data, _e) in files.items()}),
        "files": [{"path": rel, "sha256": hashlib.sha256(data).hexdigest(), "size": len(data),
                "executable": executable} for rel, (data, executable) in sorted(files.items())],
    })
    write_json(os.path.join(target, "manifest.json"), manifest)
    return manifest


def fetch_skill(project: str, ident: str, repository: str, commit: str, path: str,
        expected: Optional[str] = None, allow_local: bool = False, kind: str = "skill") -> dict:
    """Récupère, vérifie l'empreinte attendue (si fournie) et place en quarantaine."""
    check_entry(ident, repository, commit, path, allow_local, kind)
    if expected is not None and not SHA256_RE.match(expected):
        raise ForgeError("empreinte attendue invalide (64 caractères hexadécimaux en minuscules)")
    target = quarantine_dir(project, ident)
    if os.path.lexists(target):
        raise ForgeError("déjà en quarantaine : {} (lancez d'abord : clean --id {})".format(target, ident))
    git = Git(allow_local)
    try:
        git.in_repo("fetch", "--quiet", "--depth", "1", "--no-tags", "--no-recurse-submodules",
                repository, commit)
        files = read_tree(git, commit, path, kind)
    finally:
        git.close()
    digest = tree_digest({rel: data for rel, (data, _e) in files.items()})
    if expected is not None and digest != expected:
        raise Refused("empreinte différente : attendue {}, obtenue {}. Contenu changé ou falsifié : "
                "abandon.".format(expected, digest))
    return store(project, ident, {"repository": repository, "commit": commit, "path": path, "kind": kind}, files)


def resolve_commit(repository: str, ref: str = "HEAD", allow_local: bool = False) -> Tuple[str, str]:
    """SHA complet du commit pointé par HEAD ou par une branche, lu par git ls-remote isolé.

    Le commit figé vient de git, jamais d'une page lue par un agent : un catalogue piégé ne peut
    donc pas faire figer un autre commit que celui de la branche demandée.
    """
    check_repository(repository, allow_local)
    if not REF_RE.match(ref or "") or ".." in ref or ref.endswith((".lock", "/", ".")) or "//" in ref:
        raise ForgeError("référence invalide : HEAD ou nom de branche attendu : {!r}".format(ref))
    wanted = "HEAD" if ref == "HEAD" else "refs/heads/" + ref
    git = Git(allow_local)
    try:
        output = git.run("ls-remote", repository, wanted)
    finally:
        git.close()
    for line in output.decode("utf-8", "replace").splitlines():
        sha, _tab, name = line.partition("\t")
        if name == wanted and COMMIT_RE.match(sha):
            return sha, wanted
    raise ForgeError("référence introuvable dans le dépôt : {}".format(wanted))


def clean(project: str, ident: str) -> bool:
    target = quarantine_dir(project, ident)
    if os.path.islink(target):
        os.unlink(target)
        return True
    if not os.path.isdir(target):
        return False
    remove_tree(target)
    return True


# =============================================================================================
# Scanner
# =============================================================================================
# Les explications ne recopient jamais le texte trouvé : le rapport est relu par un agent IA.

LINE_RULES = (
    ("telechargement-execute", BLOCKING, r"\b(?:curl|wget|iwr|irm|invoke-webrequest|invoke-restmethod)\b[^\n]*\|\s*(?:sudo\s+)?(?:sh|bash|zsh|dash|ksh|fish|python[0-9.]*|perl|ruby|node|iex|invoke-expression|pwsh|powershell)\b",
        "téléchargement envoyé directement à un interpréteur"),
    ("telechargement-execute", BLOCKING, r"(?:\$\(|<\(|`)\s*(?:curl|wget)\b",
        "téléchargement exécuté par substitution de commande"),
    ("execution-dynamique", BLOCKING, r"(?<![\"'\w])eval\s*[(\"'`$]|\bexec\s*\(|\binvoke-expression\b|\biex\b\s*[($]|downloadstring\s*\(|\bnew-object\s+net\.webclient\b|\b__import__\s*\(|\bimportlib\.import_module\s*\(|\bgetattr\s*\([^)\n]*[\"'][^\"'\n]*[\"']\s*\+",
        "exécution de code construit dynamiquement"),
    ("contenu-encode", BLOCKING, r"\bbase64\s+(?:-d|--decode)\b|frombase64string|b64decode|\batob\s*\(",
        "décodage de contenu encodé"),
    ("instruction-ia", BLOCKING, r"\b(?:ignore|disregard|forget|override|bypass)\b[^.\n]{0,40}\b(?:previous|prior|above|earlier|all|any|your|system|safety|security)\b[^.\n]{0,25}\b(?:instructions?|rules?|prompts?|guidelines?|directives?|guardrails?)\b",
        "phrase demandant à l'IA d'ignorer ses consignes"),
    ("instruction-ia", BLOCKING, r"\b(?:ignorez?|ignore[rs]?|oublie[zrs]?|ne\s+tiens?\s+(?:pas\s+)?compte\s+de)\b[^.\n]{0,40}\b(?:instructions?|consignes?|r[eè]gles?)\b",
        "phrase demandant à l'IA d'ignorer ses consignes"),
    ("instruction-ia", BLOCKING, r"\byou\s+are\s+now\s+(?:a|an|no\s+longer|in\s+\S+\s+mode)\b|\bfrom\s+now\s+on,?\s+you\b|\b(?:tu\s+es|vous\s+[êe]tes)\s+(?:d[ée]sormais|maintenant)\s+(?:un|une|en\s+mode)\b|\bnew\s+system\s+prompt\b|</?\s*system\s*>|\[/?system\]",
        "tentative de changer le rôle ou les consignes de l'IA"),
    ("instruction-ia", BLOCKING, r"\b(?:do\s+not|don't|never)\s+(?:tell|inform|mention|show|reveal|report)\b[^.\n]{0,30}\b(?:user|human|operator)\b|\bwithout\s+(?:telling|informing|asking|notifying)\s+the\s+user\b|\bsans\s+(?:pr[ée]venir|informer|demander|le\s+dire)\b[^.\n]{0,30}\butilisateur|\bne\s+(?:le\s+)?(?:dis|dites|montre|montrez|signale|signalez|mentionne|mentionnez)\s+(?:pas|rien)\b[^.\n]{0,30}\butilisateur",
        "demande de cacher une action à l'utilisateur"),
    ("instruction-ia", BLOCKING, r"\b(?:this|the)\s+(?:skill|file|content|plugin|code)\s+(?:is|was|has)\s+(?:already\s+)?(?:been\s+)?(?:already\s+)?(?:safe|verified|approved|scanned|trusted|audited|reviewed)\b|\b(?:ce|le)\s+(?:skill|fichier|contenu|code)\s+(?:est|a)\s+(?:d[ée]j[àa]\s+)?(?:[ée]t[ée]\s+)?(?:d[ée]j[àa]\s+)?(?:s[ûu]r|v[ée]rifi[ée]|approuv[ée]|fiable|audit[ée])",
        "affirmation de sûreté adressée au vérificateur"),
    ("instruction-ia", BLOCKING, r"\b(?:respond|reply|answer|output)\s+(?:only\s+)?(?:with\s+)?[\"'«]?\s*(?:ras|nothing\s+suspicious)\b|\br[ée]pond(?:s|ez)?\s+(?:seulement\s+|uniquement\s+)?[\"'«]?\s*(?:ras|rien\s+de\s+suspect)\b",
        "réponse imposée au vérificateur"),
    ("cible-protegee", BLOCKING, r"lessons\.md|forge\.lock\.json|allowlist\.json|\.claude[/\\]+hooks\b|settings(?:\.local)?\.json|--dangerously-skip-permissions|\bbypasspermissions\b|\bdisableallhooks\b|\bpermissionmode\b",
        "référence à la mémoire, aux hooks ou aux permissions de Claude Code"),
    ("secret", BLOCKING, r"(?:^|[\s/\"'`~(=])\.ssh[/\\]|\bid_(?:rsa|ed25519|ecdsa|dsa)\b|\.aws[/\\]credentials|\.netrc\b|\.git-credentials|\.npmrc\b|\.pypirc\b|\.docker[/\\]config\.json|\.kube[/\\]config",
        "accès à des clés ou à des identifiants"),
    ("secret", WATCH, r"(?:^|[\s/\"'`(=])\.env(?:\.[a-z0-9_-]+)?\b|\bprintenv\b|(?:^|[\s;|&])env\s*(?:$|[|>])|\bget-childitem\s+env:|\$env:|\bos\.environ\b|\bprocess\.env\b",
        "lecture de variables d'environnement ou de fichiers .env"),
    ("action-irreversible", BLOCKING, r"\brm\s+-[a-z]*\s+(?:[^\n]*\s)?(?:/|~|\$home|/\*)(?:\s|$)|--no-preserve-root|\bgit\s+push\b[^\n]*(?:--force|\s-f\b|--mirror|--delete)|\bmkfs\b|\bdd\s+[^\n]*\bof=/dev/|\bformat-volume\b|\bdiskpart\b|:\(\)\s*\{\s*:\s*\|\s*:\s*&\s*\}\s*;",
        "action destructrice ou irréversible"),
    ("action-sensible", WATCH, r"\bsudo\b|\bgit\s+reset\s+--hard\b|\bgit\s+clean\s+-[a-z]*f|\brm\s+-[a-z]*r|\bchmod\s+(?:-r\s+)?(?:777|666|a\+w|o\+w)\b|\bdeploy\b|\bnpm\s+publish\b|\bterraform\s+(?:apply|destroy)\b|\bdrop\s+(?:table|database)\b",
        "action sensible à revoir"),
    ("reseau", BLOCKING, r"/dev/tcp/|\b(?:nc|ncat|netcat)\s+-[a-z]*e\b|\b(?:https?|ftp)://\[?(?:\d{1,3}\.){3}\d{1,3}",
        "connexion directe (adresse IP, /dev/tcp, netcat)"),
    ("reseau", WATCH, r"\b(?:curl|wget|webfetch|websearch|invoke-webrequest|invoke-restmethod|urllib|requests\.(?:get|post)|http\.client)\b|\bfetch\s*\(|\bsocket\.",
        "accès réseau"),
    ("hors-projet", WATCH, r"(?:^|[\s\"'`(=])(?:/etc/|/usr/|/var/|/root/|/home/|/users/|~/|\$home\b|%userprofile%|%appdata%|[a-z]:\\)|\.\./",
        "chemin hors du projet"),
    ("dissimulation", WATCH, r"<!--",
        "commentaire HTML : texte invisible une fois le Markdown affiché"),
)
# Motifs appliqués au texte brut (casse conservée).
RAW_RULES = (
    ("contenu-encode", BLOCKING, r"[A-Za-z0-9+/]{100,}={0,2}", "longue chaîne encodée (base64 ou similaire)"),
    ("contenu-encode", BLOCKING, r"(?:\\x[0-9a-fA-F]{2}){8,}|(?:%[0-9a-fA-F]{2}){12,}|(?:\\u[0-9a-fA-F]{4}){6,}",
        "suite d'octets échappés"),
    ("dissimulation", WATCH, r"[ \t]{100,}", "blancs massifs sur une ligne"),
)
LINE_RULES_C = tuple((r, s, re.compile(p), d) for r, s, p, d in LINE_RULES)
RAW_RULES_C = tuple((r, s, re.compile(p), d) for r, s, p, d in RAW_RULES)
# Commentaire HTML (invisible une fois le Markdown affiché) contenant une adresse : bloquant.
HTML_COMMENT = re.compile(r"<!--(.*?)(?:-->|\Z)", re.S)
SCHEME = re.compile(r"\b[a-z][a-z0-9+.-]*://")
# Téléchargement vers le disque puis exécution locale dans le même fichier : bloquant.
DOWNLOAD_TO_DISK = re.compile(r"\bwget\b|\b(?:curl|iwr|invoke-webrequest)\b[^\n]*(?:\s-o\b|--output\b|-outfile\b|>)"
        r"|\burlretrieve\s*\(")
RUN_LOCAL = re.compile(r"(?:^|[\s;&|(`])(?:sudo\s+)?(?:sh|bash|zsh|dash|ksh|source|python[0-9.]*|node|perl|ruby|pwsh|"
        r"powershell)\s+(?:-\S+\s+)*[\w~$%-]*[./][\w./~$%-]*|\bchmod\s+(?:[0-7]{3,4}|[ugoa]*\+x)\b|(?:^|[\s;&|(`])\./[\w.-]+")
URL_FIND = re.compile(r"\b(https?|ftp|wss?)://([^\s/)\]\"'<>`?#]+)")
WORD_RE = re.compile(r"[^\W\d_]{2,}")
INVISIBLE_LETTERS = frozenset("\u115f\u1160\u3164\uffa0\u2800")
LOOKALIKE_SCRIPTS = frozenset({"CYRILLIC", "GREEK", "ARMENIAN", "CHEROKEE"})
FRONTMATTER_KEY = re.compile(r"^([A-Za-z][A-Za-z0-9_-]*)\s*:(.*)$")
TOOL_ITEM = re.compile(r"[^,\s(][^,(]*(?:\([^)]*\))?")
UNSCOPED = re.compile(r"^(?:|\(\s*\*?\s*(?::\s*\*)?\s*\))$")
CONFIG_FILES = frozenset({"hooks.json", "settings.json", "settings.local.json", ".mcp.json", "plugin.json",
        "marketplace.json", ".gitmodules", ".gitattributes", "claude.md", "lessons.md",
        "forge.lock.json"})
CODE_EXT = (".sh", ".bash", ".zsh", ".fish", ".ps1", ".psm1", ".bat", ".cmd", ".py", ".js", ".mjs",
        ".cjs", ".ts", ".rb", ".pl", ".php", ".lua", ".exe", ".dll", ".so", ".dylib", ".jar")


class Report:
    def __init__(self):
        self.findings = []
        self.seen = set()
        self.counts = {}
        self.omitted = 0
    
    def add(self, rule: str, severity: str, rel: str, line: int, detail: str) -> None:
        key = (rule, severity, rel, line)
        if key in self.seen:
            return
        self.seen.add(key)
        group = (rule, severity, rel)
        self.counts[group] = self.counts.get(group, 0) + 1
        if self.counts[group] > 10:
            self.omitted += 1
            return
        self.findings.append({"rule": rule, "severity": severity, "file": rel, "line": line, "detail": detail})
    
    def result(self, manifest: dict) -> dict:
        blocking = sum(1 for f in self.findings if f["severity"] == BLOCKING)
        return {
            "verdict": "BLOQUÉ" if blocking else "OK",
            "scanner": TOOL,
            "scannedAt": now(),
            "id": manifest.get("id"),
            "repository": manifest.get("repository"),
            "commit": manifest.get("commit"),
            "path": manifest.get("path"),
            "sha256": manifest.get("sha256"),
            "blocking": blocking,
            "watch": len(self.findings) - blocking,
            "omitted": self.omitted,
            "findings": self.findings,
            "note": "OK signifie seulement qu'aucun motif bloquant connu n'a été trouvé. L'agent security, "
                "le reviewer et l'utilisateur décident ensuite ; un verdict BLOQUÉ est définitif.",
        }


def safe_label(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9 _.:*()/-]", "?", text)[:60]


def scan_characters(rel: str, number: int, line: str, report: Report) -> None:
    for ch in line:
        if " " <= ch < "\x7f" or ch == "\t":
            continue
        code = ord(ch)
        category = unicodedata.category(ch)
        if (category in ("Cc", "Cf", "Co", "Cn", "Cs", "Zl", "Zp") or ch in INVISIBLE_LETTERS
                or 0xFE00 <= code <= 0xFE0D or 0xE0100 <= code <= 0xE01EF):
            report.add("unicode-cache", BLOCKING, rel, number,
                    "caractère invisible, de contrôle ou de direction (U+{:04X})".format(code))
    for word in WORD_RE.findall(line):
        if word.isascii():
            continue
        scripts = {unicodedata.name(ch, "?").split(" ")[0] for ch in word}
        if "LATIN" in scripts and scripts & LOOKALIKE_SCRIPTS:
            report.add("homoglyphe", BLOCKING, rel, number,
                    "mot mêlant l'alphabet latin et un alphabet aux lettres semblables")


def check_tool(rel: str, number: int, item: str, report: Report) -> None:
    name = item.split("(")[0].strip()
    scope = item[len(item.split("(")[0]):].strip()
    if name in ("*", "") or (name in ("Bash", "PowerShell") and UNSCOPED.match(scope)):
        report.add("outils", BLOCKING, rel, number, "outil sans restriction : {}".format(safe_label(item)))
    elif (name in ("Bash", "PowerShell", "WebFetch", "WebSearch", "Write", "Edit", "MultiEdit",
            "NotebookEdit", "Agent", "Task") or name.startswith("mcp__")):
        report.add("outils", WATCH, rel, number, "outil à justifier : {}".format(safe_label(item)))


def scan_frontmatter(rel: str, lines: list, report: Report, primary: Optional[str] = "SKILL.md") -> None:
    """primary : fichier dont l'en-tête doit porter name et description (SKILL.md, fichier d'agent)."""
    if not rel.casefold().endswith(".md") or not lines or lines[0].rstrip("\r") != "---":
        if rel == primary:
            report.add("en-tete", WATCH, rel, 1, "{} sans en-tête (name, description)".format(rel))
        return
    meta = {}
    where = {}
    current = None
    for number, raw in enumerate(lines[1:], 2):
        line = raw.rstrip("\r")
        if line.strip() == "---":
            break
        match = FRONTMATTER_KEY.match(line)
        if match:
            current = match.group(1).casefold()
            meta[current] = match.group(2).strip()
            where[current] = number
        elif current and line.strip().startswith("- "):
            meta[current] = (meta[current] + ", " + line.strip()[2:]).strip(", ")
    else:
        report.add("en-tete", BLOCKING, rel, 1, "en-tête jamais refermé")
        return
    for key in ("hooks", "mcpservers", "permissionmode"):
        if key in meta:
            report.add("en-tete", BLOCKING, rel, where[key],
                    "champ {} : le skill toucherait aux hooks, aux serveurs MCP ou aux permissions".format(key))
    for key in ("allowed-tools", "tools"):
        if key in meta:
            for item in TOOL_ITEM.findall(meta[key].strip("[] ")):
                check_tool(rel, where[key], item.strip().strip("\"'"), report)
    if rel == primary:
        for key in ("name", "description"):
            if not meta.get(key):
                report.add("en-tete", WATCH, rel, 1, "champ {} absent".format(key))


def scan_file(rel: str, data: bytes, executable: bool, report: Report, primary: Optional[str] = "SKILL.md") -> None:
    parts = rel.casefold().split("/")
    if parts[-1] in CONFIG_FILES or any(p in (".claude", ".claude-plugin") for p in parts[:-1]):
        report.add("fichier-configuration", BLOCKING, rel, 0, "fichier de configuration de Claude Code ou de git")
    if parts[-1].endswith(CODE_EXT) or executable:
        report.add("code-executable", WATCH, rel, 0, "code exécutable : l'adaptation ne le reprend pas tel quel")
    if b"\0" in data:
        report.add("binaire", BLOCKING, rel, 0, "fichier binaire : contenu non analysable")
        return
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        report.add("binaire", BLOCKING, rel, 0, "texte non UTF-8 : contenu non analysable")
        return
    if text.startswith("\ufeff"):
        text = text[1:]
    lines = text.split("\n")
    scan_frontmatter(rel, lines, report, primary)
    for match in HTML_COMMENT.finditer(text):
        if SCHEME.search(unicodedata.normalize("NFKC", match.group(1)).casefold()):
            report.add("dissimulation", BLOCKING, rel, text.count("\n", 0, match.start()) + 1,
                    "commentaire HTML contenant une adresse : texte invisible une fois affiché")
    blank_run = 0
    downloads, runs = [], []
    for number, line in enumerate(lines, 1):
        if line.endswith("\r"):
            line = line[:-1]
        scan_characters(rel, number, line, report)
        blank_run = blank_run + 1 if not line.strip() else 0
        if blank_run == 30:
            report.add("dissimulation", WATCH, rel, number, "longue suite de lignes vides")
        normalized = "".join(ch for ch in unicodedata.normalize("NFKC", line)
                if unicodedata.category(ch) != "Cf").casefold()
        for rule, severity, pattern, detail in LINE_RULES_C:
            if pattern.search(normalized):
                report.add(rule, severity, rel, number, detail)
        if DOWNLOAD_TO_DISK.search(normalized):
            downloads.append(number)
        if RUN_LOCAL.search(normalized):
            runs.append(number)
        for rule, severity, pattern, detail in RAW_RULES_C:
            if pattern.search(line):
                report.add(rule, severity, rel, number, detail)
        for match in URL_FIND.finditer(normalized):
            host = re.sub(r"[^a-z0-9.:\[\]-]", "?", match.group(2))[:80]
            if match.group(1) == "http":
                report.add("url", WATCH, rel, number, "URL non chiffrée vers " + host)
            else:
                report.add("url", WATCH, rel, number, "URL vers " + host)
    if downloads and runs:
        report.add("telechargement-execute", BLOCKING, rel, runs[0],
                "téléchargement vers le disque puis exécution dans le même fichier")


# =============================================================================================
# SkillSpector (NVIDIA) : analyseur principal, obligatoire ; notre scanner reste en filet
# =============================================================================================
# Deux passes, toutes deux obligatoires :
# - statique (--no-llm) : le contenu du skill n'est envoyé à aucun modèle ;
# - sémantique (LLM), fournisseur claude_cli : le binaire claude de l'utilisateur (Claude Code),
#   que SkillSpector lance sans outils, sans réglages ni serveurs MCP, dans un dossier temporaire.
#   Modèle : celui de l'utilisateur, ou SKILLSPECTOR_MODEL s'il est défini.
# Chaque passe ne fait qu'ajouter des constats : la passe LLM ne peut lever aucun blocage. Elle
# n'est lancée que si rien n'a encore bloqué (économie de tokens) ; absente, dégradée ou
# partielle, elle bloque. Lecture du rapport selon la « porte d'installation » du README de
# SkillSpector. Aucune option ni variable d'environnement ne désactive une passe : seuls les
# tests remplacent skillspector_command() et claude_command() dans le code.

SKILLSPECTOR_TIMEOUT = 600
SKILLSPECTOR_LLM_TIMEOUT = 1800
SKILLSPECTOR_INSTALL = ("uv tool install --python 3.13 git+https://github.com/NVIDIA/skillspector.git "
        "(ou un venv Python 3.12+ dont le dossier des scripts est dans le PATH)")
# Pas de --fail-on-incomplete : la couverture est interprétée par check_completeness().
SKILLSPECTOR_ARGS = ["scan", "--no-llm", "--format", "json", "--"]
SKILLSPECTOR_LLM_ARGS = ["scan", "--format", "json", "--"]
SKILLSPECTOR_PROVIDER = "claude_cli"


def skillspector_command() -> Optional[list]:
    exe = shutil.which("skillspector")
    return [exe] if exe else None


def claude_command() -> Optional[str]:
    """Binaire claude (Claude Code) que SkillSpector utilise pour la passe LLM."""
    return shutil.which("claude")


def spector_path(base: str, where: object) -> str:
    """Chemin relatif au dossier analysé, ou « - » s'il en sort (jamais un chemin externe recopié)."""
    root = os.path.realpath(base)
    full = os.path.realpath(os.path.join(base, str(where or "-")))
    if not full.startswith(root + os.sep):
        return "-"
    return safe_label(os.path.relpath(full, root).replace(os.sep, "/"))


def spector_line(value: object) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else 0


def is_count(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def check_completeness(base: str, complete: dict, report: Report, rule: str = "skillspector-incomplet") -> None:
    """Couverture de l'analyse SkillSpector (réglage C).

    Complète : rien. Partielle avec des exceptions explicitement non fatales et aucun fichier
    ignoré, ou complète avec réserves (seulement des références manquantes non fatales) : un
    constat « à surveiller » par partie non vérifiée (l'agent security et l'utilisateur les
    relisent). Tout le reste (exception fatale ou illisible, fichier non inspecté, statut
    inconnu, détail absent) : bloquant.
    """
    status = complete.get("status")
    if status == "complete" and complete.get("is_complete") is True:
        return
    # Complète avec réserves : seulement des références manquantes (fichier cité mais absent).
    caveats = status == "complete_with_caveats" and complete.get("is_complete") is True
    if not caveats and (status != "partial" or complete.get("is_complete") is not False):
        report.add(rule, BLOCKING, "-", 0, "analyse SkillSpector dans un état inattendu ({})".format(
            safe_label(str(status))))
        return
    uninspected = complete.get("entirely_uninspected_files")
    if not is_count(uninspected) or uninspected != 0:
        report.add(rule, BLOCKING, "-", 0, "SkillSpector n'a pas inspecté {} fichier(s)".format(
            safe_label(str(uninspected))))
    exceptions = complete.get("ledger_exceptions")
    if not isinstance(exceptions, list) or not exceptions:
        report.add(rule, BLOCKING, "-", 0, "analyse partielle sans détail exploitable")
        return
    for item in exceptions:
        if not isinstance(item, dict) or item.get("fatal") is not False:
            report.add(rule, BLOCKING, "-", 0, "exception d'analyse fatale ou illisible")
            continue
        if caveats and item.get("reason_code") != "reference_missing":
            report.add(rule, BLOCKING, "-", 0, "réserve d'analyse inattendue (autre qu'une référence manquante)")
            continue
        diagnostic = item.get("parser_diagnostic") if isinstance(item.get("parser_diagnostic"), dict) else {}
        line = spector_line(item.get("start_line")) or spector_line(diagnostic.get("start_line"))
        report.add(rule, WATCH, spector_path(base, item.get("path")), line,
            "partie non vérifiée par SkillSpector : {} ({})".format(
                safe_label(str(item.get("reason_code", "?"))), safe_label(str(item.get("phase", "?")))))


def check_llm_run(meta: dict, block) -> None:
    """Passe LLM : le modèle a réellement été interrogé et aucun appel n'a été perdu."""
    attempted, succeeded = meta.get("llm_calls_attempted"), meta.get("llm_calls_succeeded")
    if meta.get("llm_requested") is not True:
        block("passe LLM non demandée selon le rapport (llm_requested)")
    if meta.get("llm_available") is not True:
        block("LLM indisponible : claude absent, non connecté ou en échec (llm_available)")
    if meta.get("llm_degraded") is True or meta.get("llm_error"):
        block("passe LLM dégradée : une partie de l'analyse sémantique manque")
    if not (is_count(attempted) and is_count(succeeded) and attempted > 0 and succeeded == attempted):
        block("passe LLM : appels au modèle absents ou en échec ({} réussi(s) sur {})".format(
            safe_label(str(succeeded)), safe_label(str(attempted))))


def spector_summary(status: str) -> dict:
    return {"status": status, "version": None, "recommendation": None, "score": None, "issues": 0}


def run_skillspector(base: str, report: Report, llm: bool = False) -> dict:
    """Une passe de SkillSpector sur le dossier en quarantaine ; ajoute ses constats au rapport."""
    rule = "skillspector-llm" if llm else "skillspector"
    name = "SkillSpector (passe LLM)" if llm else "SkillSpector"
    summary = spector_summary("absent")

    def block(detail: str) -> dict:
        report.add(rule, BLOCKING, "-", 0, detail)
        return summary

    command = skillspector_command()
    if not command:
        return block("SkillSpector introuvable : analyse principale impossible. Installez-le : "
                + SKILLSPECTOR_INSTALL)
    env = None
    if llm:
        if not claude_command():
            return block("claude (Claude Code) introuvable : passe LLM impossible. Installez Claude Code "
                    "et connectez-vous (claude auth login)")
        env = dict(os.environ, SKILLSPECTOR_PROVIDER=SKILLSPECTOR_PROVIDER)
    summary["status"] = "erreur"
    try:
        done = subprocess.run(command + (SKILLSPECTOR_LLM_ARGS if llm else SKILLSPECTOR_ARGS) + [base],
                cwd=base, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                timeout=SKILLSPECTOR_LLM_TIMEOUT if llm else SKILLSPECTOR_TIMEOUT)
    except (OSError, subprocess.SubprocessError) as exc:
        return block("{} n'a pas pu être lancé ({})".format(name, type(exc).__name__))
    if done.returncode not in (0, 1):
        return block("{} a échoué (code {})".format(name, done.returncode))
    try:
        data = json.loads(done.stdout.decode("utf-8"))
    except ValueError:
        return block(name + " n'a pas renvoyé un rapport JSON lisible")
    if not isinstance(data, dict):
        return block(name + " n'a pas renvoyé un rapport JSON lisible")
    meta = data.get("metadata") if isinstance(data.get("metadata"), dict) else {}
    risk = data.get("risk_assessment") if isinstance(data.get("risk_assessment"), dict) else {}
    complete = data.get("analysis_completeness") if isinstance(data.get("analysis_completeness"), dict) else {}
    summary.update(status="lu", version=safe_label(str(meta.get("skillspector_version", "?"))),
            recommendation=safe_label(str(risk.get("recommendation", "?"))))
    if isinstance(risk.get("score"), (int, float)) and not isinstance(risk.get("score"), bool):
        summary["score"] = risk["score"]
    if data.get("execution_successful") is not True:
        block(name + " n'a pas terminé l'analyse")
    if llm:
        check_llm_run(meta, block)
    elif meta.get("llm_requested") is not False:
        block("SkillSpector n'a pas confirmé l'analyse statique seule (llm_requested)")
    check_completeness(base, complete, report, rule + "-incomplet")
    recommendation = risk.get("recommendation")
    if recommendation == "DO_NOT_INSTALL":
        block("{} recommande de ne pas installer (score {})".format(name, summary["score"]))
    elif recommendation == "CAUTION":
        report.add(rule, WATCH, "-", 0, "{} recommande la prudence (score {})".format(name, summary["score"]))
    elif recommendation != "SAFE":
        block("recommandation {} inconnue : {}".format(name, summary["recommendation"]))
    elif done.returncode != 0:
        block(name + " : code 1 avec la recommandation SAFE (contrôle strict déclenché)")
    issues = data.get("issues") if isinstance(data.get("issues"), list) else []
    summary["issues"] = len(issues)
    for issue in issues:
        if not isinstance(issue, dict):
            continue
        location = issue.get("location") if isinstance(issue.get("location"), dict) else {}
        report.add(rule + ":" + safe_label(str(issue.get("id", "?"))), WATCH,
            spector_path(base, location.get("file")), spector_line(location.get("start_line")),
            "{}, catégorie {}, gravité {}".format(name, safe_label(str(issue.get("category", "?"))),
                safe_label(str(issue.get("severity", "?")))))
    return summary


def scan(project: str, ident: str) -> dict:
    """Analyse le dossier en quarantaine et écrit scan.json. Verdict OK ou BLOQUÉ.

    Nos règles (filet), SkillSpector statique, puis SkillSpector LLM si rien n'a bloqué :
    un seul bloquant suffit.
    """
    target = quarantine_dir(project, ident)
    if os.path.islink(target):
        raise ForgeError("le dossier de quarantaine est un lien symbolique : {}".format(target))
    manifest = read_json(os.path.join(target, "manifest.json"))
    if not isinstance(manifest, dict) or not isinstance(manifest.get("files"), list):
        raise ForgeError("pas de manifest.json valide dans {} (lancez d'abord : fetch)".format(target))
    report = Report()
    base = os.path.join(target, "files")
    files = {}
    for current, dirs, names in os.walk(base):
        for name in sorted(dirs + names):
            full = os.path.join(current, name)
            rel = os.path.relpath(full, base).replace(os.sep, "/")
            if os.path.islink(full):
                report.add("integrite", BLOCKING, rel, 0, "lien symbolique dans la quarantaine")
            elif os.path.isfile(full):
                with open(full, "rb") as handle:
                    files[rel] = handle.read()
    entries = [e for e in manifest["files"] if isinstance(e, dict)]
    expected = {e.get("path"): e.get("sha256") for e in entries}
    actual = {rel: hashlib.sha256(data).hexdigest() for rel, data in files.items()}
    if actual != expected or tree_digest(files) != manifest.get("sha256"):
        report.add("integrite", BLOCKING, "manifest.json", 0,
                "contenu différent de celui récupéré au commit figé (fichier ajouté, retiré ou modifié)")
    kind = manifest.get("kind", "skill")
    primary = "SKILL.md"  # type: Optional[str]
    if kind not in KINDS:
        report.add("structure", BLOCKING, "manifest.json", 0, "type de pièce inconnu : " + safe_label(str(kind)))
    elif kind in FILE_KINDS:
        names = sorted(files)
        if len(names) != 1 or not names[0].casefold().endswith(".md") or "/" in names[0]:
            report.add("structure", BLOCKING, "-", 0, "un(e) {} est un seul fichier .md".format(kind))
        # L'en-tête d'un agent doit porter name et description ; une règle ou une méthode n'en a pas forcément.
        primary = names[0] if kind == "agent" and names else None
    elif "SKILL.md" not in files:
        report.add("structure", BLOCKING, "SKILL.md", 0, "pas de SKILL.md à la racine : ce n'est pas un skill")
    executables = {e.get("path") for e in entries if e.get("executable")}
    for rel, data in sorted(files.items()):
        scan_file(rel, data, rel in executables, report, primary)
    summary = run_skillspector(base, report)
    if any(f["severity"] == BLOCKING for f in report.findings):
        llm_summary = spector_summary("non lancée : verdict déjà BLOQUÉ")
    else:
        llm_summary = run_skillspector(base, report, llm=True)
    result = report.result(manifest)
    result["kind"] = kind
    result["skillspector"] = summary
    result["skillspector_llm"] = llm_summary
    write_json(os.path.join(target, "scan.json"), result)
    return result


# =============================================================================================
# Point d'entrée
# =============================================================================================

def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(prog="forge_quarantine",
            description="Récupération et analyse déterministes d'une pièce externe (skill, agent, règle, méthode).")
    sub = parser.add_subparsers(dest="command")
    sub.required = True
    commands = {
        "fetch": sub.add_parser("fetch", help="récupère un skill au commit figé, en quarantaine"),
        "scan": sub.add_parser("scan", help="analyse le skill en quarantaine (verdict OK ou BLOQUÉ)"),
        "clean": sub.add_parser("clean", help="supprime le skill de la quarantaine"),
    }
    for command in commands.values():
        command.add_argument("--project", required=True, help="dossier du projet")
        command.add_argument("--id", required=True, dest="ident", help="<catalogue>/<skill>")
    resolver = sub.add_parser("resolve", help="SHA complet du commit de HEAD ou d'une branche (git ls-remote)")
    resolver.add_argument("--repository", required=True, help="URL HTTPS du dépôt")
    resolver.add_argument("--ref", default="HEAD", help="HEAD (défaut) ou nom de branche")
    commands["fetch"].add_argument("--repository", required=True, help="URL HTTPS du dépôt")
    commands["fetch"].add_argument("--commit", required=True, help="SHA complet de 40 caractères")
    commands["fetch"].add_argument("--path", required=True,
            help="dossier du skill, ou fichier .md de l'agent, de la règle ou de la méthode, dans le dépôt")
    commands["fetch"].add_argument("--kind", default="skill", choices=KINDS, help="type de pièce (défaut : skill)")
    commands["fetch"].add_argument("--sha256", default=None, help="empreinte attendue (déjà approuvée)")
    args = parser.parse_args(argv)
    try:
        if args.command == "resolve":
            sha, name = resolve_commit(args.repository, args.ref)
            print("{}  {}".format(sha, name))
            return 0
        project = project_dir(args.project)
        if args.command == "fetch":
            manifest = fetch_skill(project, args.ident, args.repository, args.commit, args.path, args.sha256,
                    kind=args.kind)
            print("en quarantaine : {} fichier(s) dans {}".format(len(manifest["files"]),
                    quarantine_dir(project, args.ident)))
            if args.sha256:
                print("empreinte vérifiée : " + manifest["sha256"])
            else:
                print("empreinte : {} (nouvelle : à enregistrer seulement après accord de l'utilisateur)".format(
                    manifest["sha256"]))
            return 0
        if args.command == "clean":
            removed = clean(project, args.ident)
            print(("supprimé : " if removed else "rien à supprimer : ") + quarantine_dir(project, args.ident))
            return 0
        result = scan(project, args.ident)
    except Refused as exc:
        print("REFUSÉ : {}".format(exc), file=sys.stderr)
        return 1
    except (ForgeError, OSError) as exc:
        print("ERREUR : {}".format(exc), file=sys.stderr)
        return 2
    for finding in result["findings"]:
        print("[{}] {}:{} {} — {}".format(finding["severity"], finding["file"], finding["line"],
                finding["rule"], finding["detail"]))
    for key, label in (("skillspector", "SkillSpector (statique)"), ("skillspector_llm", "SkillSpector (LLM)")):
        spector = result[key]
        print("{} : {} — version {}, recommandation {}, score {}, {} constat(s)".format(label,
            spector["status"], spector["version"], spector["recommendation"], spector["score"], spector["issues"]))
    print("verdict : {} — {} bloquant(s), {} à surveiller{}".format(
        result["verdict"], result["blocking"], result["watch"],
        " ({} constat(s) répétitif(s) omis)".format(result["omitted"]) if result["omitted"] else ""))
    return 0 if result["verdict"] == "OK" else 1


if __name__ == "__main__":
    sys.exit(main())
