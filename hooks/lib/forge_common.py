# -*- coding: utf-8 -*-
"""
forge_common : outils partagés par les hooks de sécurité de project-forge.

Python standard uniquement (3.8 ou plus), sans dépendance externe.

Contrat d'un hook PreToolUse de Claude Code :
  - l'événement arrive en JSON sur l'entrée standard ;
  - code de sortie 0 : l'action est autorisée ;
  - code de sortie 2 : l'action est bloquée et le message écrit sur stderr est renvoyé à Claude.
Tout autre code de sortie NE bloque PAS l'action. C'est pourquoi toute erreur (JSON illisible,
commande impossible à découper, exception imprévue) est convertie en code 2 : échec fermé.

Contenu :
  1. Chemins        : Context (projet, dossier courant, dossier personnel, dossiers temporaires)
 et résolution prudente des chemins.
  2. Commandes      : parse_command découpe une commande Bash ou PowerShell en commandes simples
 (Segment). Il suit les « cd », les sous-shells, les substitutions $(…),
 « bash -c », « eval », « powershell -Command », « cmd /c », « sudo »,
        « xargs », « find -exec »…
  3. Arguments      : lecture des options (POSIX, PowerShell, git).
  4. Point d'entrée : evaluate_event / run_hook appliquent le contrat ci-dessus.
  5. Journal        : trace des blocages et des actions sensibles autorisées (v0.5), dans
        <projet>/.claude/forge-journal/. Le journal ne décide de rien.

L'analyse est volontairement prudente : en cas de doute, elle bloque. Elle reste heuristique :
voir SECURITY.md, section « Ce qui n'est PAS protégé ».
"""
from __future__ import annotations

import base64
import binascii
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
import time
from typing import Callable, Dict, List, Optional, Sequence, Tuple

EXIT_ALLOW = 0
EXIT_BLOCK = 2
IS_WINDOWS = os.name == "nt"

# Profondeur maximale d'imbrication analysée (bash -c "sh -c 'eval …'").
# Au-delà, la commande est jugée trop obscure et bloquée.
MAX_DEPTH = 8


class HookError(Exception):
    """L'entrée ne peut pas être analysée de façon sûre : l'action sera bloquée."""


# =============================================================================
# 1. Chemins
# =============================================================================

def real_path(path: str) -> str:
    """Chemin absolu et normalisé, liens symboliques résolus quand c'est possible."""
    try:
        return os.path.realpath(path)
    except (OSError, ValueError):
        return os.path.abspath(os.path.normpath(path))


def is_within(child: str, parent: str, strict: bool = False) -> bool:
    """Vrai si `child` est `parent` ou se trouve dessous (strict : dessous uniquement)."""
    child_n = os.path.normcase(child)
    parent_n = os.path.normcase(parent)
    try:
        common = os.path.commonpath([child_n, parent_n])
    except ValueError:  # lecteurs différents sous Windows, chemins de natures différentes
        return False
    if common != parent_n:
        return False
    return child_n != parent_n if strict else True


def is_fs_root(path: str) -> bool:
    return os.path.dirname(path) == path


def is_absolute(path: str) -> bool:
    """Sous Windows, « /etc » n'est plus absolu pour Python 3.13, mais l'est pour Git Bash."""
    return os.path.isabs(path) or (IS_WINDOWS and path[:1] in ("/", "\\"))


def split_parts(path: str) -> List[str]:
    """Composants d'un chemin, quel que soit le séparateur."""
    return [part for part in re.split(r"[\\/]+", path) if part]


def default_temp_dirs() -> List[str]:
    """Dossiers temporaires du système, où suppressions et écritures sont tolérées."""
    found = [os.environ.get(name) for name in ("TMPDIR", "TMP", "TEMP")]
    found.append(tempfile.gettempdir())
    if not IS_WINDOWS:
        found.extend(["/tmp", "/var/tmp"])
    return [path for path in found if path]


# Variables reconnues : $NOM, ${NOM}, $env:NOM et ${env:NOM} (PowerShell).
_VAR_RE = re.compile(
    r"\$\{env:(?P<ps1>[A-Za-z_][A-Za-z0-9_]*)\}"
    r"|\$env:(?P<ps2>[A-Za-z_][A-Za-z0-9_]*)"
    r"|\$\{(?P<sh1>[A-Za-z_][A-Za-z0-9_]*)\}"
    r"|\$(?P<sh2>[A-Za-z_][A-Za-z0-9_]*)",
    re.IGNORECASE,
)

# Chemin Git Bash désignant un lecteur Windows : /c/Users/… -> C:/Users/…
_GITBASH_DRIVE_RE = re.compile(r"^/([A-Za-z])(?=/|$)")

# Pseudo-fichiers sans effet sur le disque (redirections vers « rien » ou vers la console).
DEVICE_PATHS = frozenset({
    "/dev/null", "/dev/stdout", "/dev/stderr", "/dev/stdin", "/dev/tty", "/dev/zero",
    "nul", "nul:", "$null", "con", "con:",
})

GLOB_CHARS = frozenset("*?[")


def is_device(token: str) -> bool:
    low = token.lower()
    return low in DEVICE_PATHS or low.startswith("/dev/fd/")


def has_glob(text: str) -> bool:
    return any(char in GLOB_CHARS for char in text)


class Context:
    """Ce que le hook sait de l'environnement : projet, dossier courant, personnel, temporaires."""

    def __init__(self, project_dir: Optional[str], cwd: Optional[str] = None,
            home: Optional[str] = None, temp_dirs: Optional[Sequence[str]] = None):
        if not isinstance(project_dir, str) or not project_dir:
            raise HookError("dossier du projet inconnu (ni CLAUDE_PROJECT_DIR ni cwd dans l'événement)")
        self.project_dir = real_path(project_dir)
        if is_fs_root(self.project_dir):
            raise HookError("le dossier du projet est la racine du disque : confinement impossible")
        self.cwd = real_path(cwd) if isinstance(cwd, str) and cwd else self.project_dir
        self.home = real_path(home if home else os.path.expanduser("~"))
        candidates = default_temp_dirs() if temp_dirs is None else list(temp_dirs)
        self.temp_dirs = []  # type: List[str]
        for candidate in candidates:
            path = real_path(candidate)
            # Garde-fou : un « dossier temporaire » qui serait la racine du disque, le dossier
            # personnel ou l'un de ses parents ouvrirait une brèche énorme. On l'ignore.
            if is_fs_root(path) or is_within(self.home, path):
                continue
            if path not in self.temp_dirs:
                self.temp_dirs.append(path)

    @classmethod
    def from_event(cls, event: dict, env: Optional[Dict[str, str]] = None) -> "Context":
        env = os.environ if env is None else env
        cwd = event.get("cwd")
        cwd = cwd if isinstance(cwd, str) and cwd else None
        project = env.get("CLAUDE_PROJECT_DIR") or cwd
        return cls(project, cwd=cwd)

    # --- appartenance --------------------------------------------------------

    def in_project(self, path: str) -> bool:
        return is_within(path, self.project_dir)

    def in_temp(self, path: str) -> bool:
        """Strictement sous un dossier temporaire, et jamais dans le projet lui-même
        (cas d'un projet situé dans un dossier temporaire)."""
        if self.in_project(path):
            return False
        return any(is_within(path, temp, strict=True) for temp in self.temp_dirs)

    def temp_summary(self) -> str:
        return ", ".join(self.temp_dirs) if self.temp_dirs else "aucun dossier temporaire reconnu"

    # --- résolution ----------------------------------------------------------

    def expand(self, token: str, cwd: Optional[str]) -> Optional[str]:
        """Remplace ~ et les variables connues. Renvoie None si une partie reste inconnue :
        dans ce cas, impossible de savoir quel fichier serait touché."""
        text = token
        if text == "~" or text.startswith("~/") or text.startswith("~\\"):
            text = self.home + text[1:]
        elif text.startswith("~"):
            return None  # ~autre_utilisateur
        temp = self.temp_dirs[0] if self.temp_dirs else None
        known = {
            "HOME": self.home, "USERPROFILE": self.home, "PWD": cwd,
            "CLAUDE_PROJECT_DIR": self.project_dir, "TMPDIR": temp, "TMP": temp, "TEMP": temp,
        }
        unknown = []

        def replace(match):
            name = next(group for group in match.groups() if group).upper()
            value = known.get(name)
            if value is None:
                unknown.append(name)
                return ""
            return value

        text = _VAR_RE.sub(replace, text)
        if unknown or "$" in text or "`" in text:
            return None
        return text

    def to_native(self, path: str) -> str:
        """Traduit les chemins Git Bash (/c/…, /tmp/…) en chemins Windows."""
        if not IS_WINDOWS:
            return path
        posix = path.replace("\\", "/")
        if posix == "/tmp" or posix.startswith("/tmp/"):
            return self.temp_dirs[0] + posix[4:] if self.temp_dirs else path
        match = _GITBASH_DRIVE_RE.match(posix)
        if match:
            rest = posix[2:]
            return match.group(1).upper() + ":" + (rest if rest else "/")
        return path

    def resolve(self, token: str, cwd: Optional[str]) -> Optional[str]:
        """Chemin réel désigné par un mot de commande, relatif à `cwd` (variables et ~ remplacés).
        Renvoie None si le chemin ne peut pas être déterminé."""
        text = self.expand(token, cwd)
        if text is None:
            return None
        text = self.to_native(text)
        if not is_absolute(text):
            if cwd is None:
                return None  # dossier courant inconnu (après « cd $X » par exemple)
            text = os.path.join(cwd, text)
        return real_path(text)

    def resolve_literal(self, path: str) -> str:
        """Chemin réel d'un paramètre d'outil (Read, Write…) : pris tel quel, sans variables."""
        text = self.to_native(path)
        if not is_absolute(text):
            text = os.path.join(self.cwd, text)
        return real_path(text)


def describe_path(path: str, limit: int = 2000) -> str:
    """Décrit ce qui existe à `path`, pour expliquer ce qui aurait été touché."""
    if has_glob(os.path.basename(path)):
        return "les éléments correspondant à « {} »".format(path)
    if not os.path.lexists(path):
        return "« {} » (inexistant pour l'instant)".format(path)
    if os.path.islink(path):
        return "le lien « {} »".format(path)
    if os.path.isdir(path):
        count = 0
        for _root, dirs, files in os.walk(path):
            count += len(dirs) + len(files)
            if count >= limit:
                return "le dossier « {} » (plus de {} éléments)".format(path, limit)
        return "le dossier « {} » ({} élément{})".format(path, count, "s" if count > 1 else "")
    return "le fichier « {} »".format(path)


def short(text: str, limit: int = 160) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else text[:limit - 1] + "…"


# =============================================================================
# 2. Découpage des commandes
# =============================================================================

class Segment:
    """Une commande simple, après retrait des préfixes (sudo, env, VAR=…)."""

    def __init__(self, argv: List[str], redirects: List[Tuple[str, str]], cwd: Optional[str],
            shell: str, original: List[str], via_xargs: bool = False, nested: bool = False):
        self.argv = argv       # commande réelle et ses arguments
        self.redirects = redirects    # [(opérateur, cible)], ex. (">", "out.txt")
        self.cwd = cwd         # dossier courant au moment de la commande (None : inconnu)
        self.shell = shell            # "bash" ou "powershell" (cmd.exe est traité comme PowerShell)
        self.original = original      # mots d'origine, préfixes compris, pour les messages
        self.via_xargs = via_xargs    # les arguments réels viendront de l'entrée standard
        self.nested = nested          # issue d'une substitution $(…) : sa sortie sert d'argument
        self.piped = False     # reçoit la sortie d'une autre commande (« a | b »)

    @property
    def name(self) -> str:
        return command_name(self.argv[0]) if self.argv else ""

    @property
    def args(self) -> List[str]:
        return self.argv[1:]

    @property
    def prefix(self) -> List[str]:
        """Mots retirés en tête (VAR=…, sudo, env…)."""
        return self.original[:len(self.original) - len(self.argv)]

    def text(self) -> str:
        words = self.original or self.argv
        redirects = ["{} {}".format(op, target) for op, target in self.redirects]
        return short(" ".join(list(words) + redirects))

    def __repr__(self) -> str:
        return "Segment({!r}, cwd={!r})".format(self.argv, self.cwd)


def command_name(word: str) -> str:
    """Nom de commande normalisé : sans chemin, en minuscules, sans extension Windows."""
    base = re.split(r"[\\/]", word)[-1].lower()
    for suffix in (".exe", ".cmd", ".bat"):
        if base.endswith(suffix):
            return base[:-len(suffix)]
    return base


POSIX_SHELLS = frozenset({"bash", "sh", "zsh", "dash", "ksh", "ash", "mksh", "fish"})
POWERSHELLS = frozenset({"powershell", "pwsh"})
CD_COMMANDS = frozenset({"cd", "chdir", "pushd", "set-location", "sl", "push-location"})
POP_COMMANDS = frozenset({"popd", "pop-location"})

# Mots qui précèdent une commande sans en être une.
PREFIX_WORDS = frozenset({"if", "then", "else", "elif", "do", "while", "until", "!", "{", "}",
            "time", "coproc"})

# Commandes qui en lancent une autre : on les retire pour analyser la vraie commande.
WRAPPERS = frozenset({
    "sudo", "doas", "env", "nohup", "nice", "ionice", "command", "builtin", "exec", "stdbuf",
    "timeout", "xargs", "watch", "busybox", "caffeinate", "unbuffer", "chronic", "pkexec", "run0",
    "setsid",
})
WRAPPER_VALUE_OPTIONS = {
    "sudo": {"-u", "-g", "-h", "-p", "-C", "-D", "-r", "-t", "-U", "-T", "--user", "--group",
        "--host", "--prompt", "--chdir", "--role", "--type", "--other-user",
        "--close-from", "--command-timeout"},
    "doas": {"-u", "-C"},
    "env": {"-u", "--unset", "-C", "--chdir", "-S", "--split-string"},
    "nice": {"-n", "--adjustment"},
    "ionice": {"-c", "-n", "-p", "-P", "-u", "--class", "--classdata"},
    "timeout": {"-s", "--signal", "-k", "--kill-after"},
    "xargs": {"-I", "-n", "-L", "-P", "-d", "-E", "-s", "-a", "--arg-file", "--delimiter",
        "--max-args", "--max-procs", "--max-lines", "--replace", "--eof", "--max-chars"},
    "watch": {"-n", "--interval"},
    "stdbuf": {"-i", "-o", "-e"},
    "exec": {"-a"},
}
WRAPPER_POSITIONALS = {"timeout": 1}  # « timeout 5 commande » : la durée précède la commande

_ASSIGNMENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(\[[^\]]*\])?\+?=")
_PS_ASSIGNMENT_RE = re.compile(r"^\$[\w:]+(\[[^\]]*\])?[-+*/?]?=")

# Opérateurs reconnus, du plus long au plus court.
_OPERATORS = sorted({
    "&>>", "<<<", "<<-", ";;&", ";;", "&&", "||", "|&", "&>", ">>", ">|", ">&", "<&", "<>", "<<",
    ";", "&", "|", "(", ")", "<", ">", "\n", "{", "}",
}, key=len, reverse=True)
REDIRECT_OPS = frozenset({">", ">>", ">|", "&>", "&>>", "<>", ">&", "<&", "<", "<<", "<<<", "<<-"})
WRITE_REDIRECT_OPS = frozenset({">", ">>", ">|", "&>", "&>>", "<>", ">&"})
HEREDOC_OPS = frozenset({"<<", "<<-", "<<<"})
_PUNCTUATION = {"bash": "();<>|&\n", "powershell": "();<>|&\n{}"}

# « 2>fichier », « 2>&1 » : le numéro de descripteur est retiré avant le découpage.
_FD_PREFIX_RE = re.compile(r"(^|[\s;&|(])\d+(?=[<>])")

# Les substitutions $(…) et `…` sont analysées à part, puis remplacées par ce mot,
# qui se comporte comme une variable inconnue.
SUBST_PLACEHOLDER = "$__FORGE_SUBST__"

# Caractères Unicode privés qui masquent la ponctuation placée entre guillemets.
_HIDE_BASE = 0xE000


def is_fd_dup(op: str, target: str) -> bool:
    """« >&2 », « <&0 », « >&- » : duplication ou fermeture de descripteur, pas un fichier."""
    return op in (">&", "<&") and (target.isdigit() or target == "-")


def _split_operators(token: str) -> List[str]:
    out, i = [], 0
    while i < len(token):
        for op in _OPERATORS:
            if token.startswith(op, i):
                out.append(op)
                i += len(op)
                break
        else:
            out.append(token[i])
            i += 1
    return out


def unquote(token: str) -> str:
    if len(token) >= 2 and token[0] == token[-1] and token[0] in "'\"":
        return token[1:-1]
    return token


def _hide(char: str, punctuation: str) -> str:
    index = punctuation.find(char)
    return chr(_HIDE_BASE + index) if index >= 0 else char


def _reveal(word: str, punctuation: str) -> str:
    out = []
    for char in word:
        code = ord(char) - _HIDE_BASE
        out.append(punctuation[code] if 0 <= code < len(punctuation) else char)
    return "".join(out)


def _protect_quoted(text: str, shell: str) -> str:
    """Masque la ponctuation placée entre guillemets ou échappée (« \\; »), pour qu'un « ; »
    ou un « | » entre guillemets reste un argument et ne soit pas pris pour un opérateur."""
    punctuation = _PUNCTUATION[shell]
    escape = "\\" if shell == "bash" else "`"
    out = []
    quote = None
    i, n = 0, len(text)
    while i < n:
        char = text[i]
        if char == escape and quote != "'" and i + 1 < n:
            out.append(char)
            out.append(_hide(text[i + 1], punctuation))
            i += 2
            continue
        if quote is None and char in "'\"":
            quote = char
        elif quote is not None and char == quote:
            quote = None
        elif quote is not None:
            char = _hide(char, punctuation)
        out.append(char)
        i += 1
    return "".join(out)


def _tokenize(text: str, shell: str) -> List[Tuple[str, str]]:
    """Découpe en mots et opérateurs. Bash : règles POSIX (guillemets retirés, « \\ » échappe).
    PowerShell : « \\ » n'échappe rien (chemins Windows) ; les guillemets sont retirés ensuite."""
    punctuation = _PUNCTUATION[shell]
    lexer = shlex.shlex(_protect_quoted(text, shell), posix=(shell == "bash"),
            punctuation_chars=punctuation)
    lexer.whitespace = " \t\r"   # le saut de ligne sépare des commandes : ce n'est pas un blanc
    lexer.whitespace_split = True
    lexer.commenters = ""        # « # » n'est pas traité comme un commentaire (analyse prudente)
    try:
        raw = list(lexer)
    except ValueError as exc:
        raise HookError("commande impossible à découper ({})".format(exc))
    tokens = []  # type: List[Tuple[str, str]]
    for token in raw:
        if token and all(char in punctuation for char in token):
            tokens.extend(("op", op) for op in _split_operators(token))
        else:
            word = _reveal(token, punctuation)
            tokens.append(("word", word if shell == "bash" else unquote(word)))
    return tokens


# --- documents intégrés (heredoc) ------------------------------------------------

_HEREDOC_RE = re.compile(
    r"(?<!<)<<(?!<)(-?)[ \t]*(?:'([^'\n]*)'|\"([^\"\n]*)\"|(\\?[A-Za-z_][A-Za-z0-9_.-]*))"
)
_HEREDOC_RUNNERS = POSIX_SHELLS | POWERSHELLS | {"eval", "source"}


def _outside_quotes(line: str) -> List[bool]:
    """Pour chaque caractère : vrai s'il est hors guillemets."""
    mask = []
    quote = None
    escaped = False
    for char in line:
        mask.append(quote is None and not escaped)
        if escaped:
            escaped = False
        elif char == "\\" and quote != "'":
            escaped = True
        elif quote is None and char in "'\"":
            quote = char
        elif quote is not None and char == quote:
            quote = None
    return mask


def _heredoc_markers(line: str) -> List[Tuple[bool, str, bool]]:
    """[(tabulations retirées, délimiteur, délimiteur entre guillemets)] des « <<EOF » de la ligne."""
    mask = _outside_quotes(line)
    found = []
    for match in _HEREDOC_RE.finditer(line):
        if not mask[match.start()]:
            continue
        if match.group(2) is not None:
            delimiter, quoted = match.group(2), True
        elif match.group(3) is not None:
            delimiter, quoted = match.group(3), True
        else:
            raw = match.group(4)
            delimiter, quoted = raw.lstrip("\\"), raw.startswith("\\")
        if delimiter:
            found.append((match.group(1) == "-", delimiter, quoted))
    return found


def _line_feeds_shell(line: str) -> bool:
    """Le document intégré de cette ligne est-il envoyé à un shell (donc exécuté) ?"""
    words = re.findall(r"[A-Za-z0-9_./\\-]+", line)
    return any(command_name(word) in _HEREDOC_RUNNERS for word in words)


def strip_heredocs(text: str) -> str:
    """Retire le contenu des documents intégrés (cat > f <<'EOF' … EOF) : c'est du texte écrit
    dans un fichier, pas des commandes. Exceptions :
      - un document envoyé à un shell (« bash <<EOF ») est conservé, car il sera exécuté ;
      - si le délimiteur n'est pas entre guillemets, bash exécute les $(…) du contenu :
        ces substitutions sont conservées pour être analysées."""
    lines = text.split("\n")
    out = []  # type: List[str]
    i = 0
    while i < len(lines):
        line = lines[i]
        out.append(line)
        i += 1
        for strip_tabs, delimiter, quoted in _heredoc_markers(line):
            keep = _line_feeds_shell(line)
            while i < len(lines):
                body = lines[i]
                i += 1
                candidate = body.lstrip("\t") if strip_tabs else body
                if candidate.rstrip("\r") == delimiter:
                    break
                if keep:
                    out.append(body)
                elif not quoted:
                    out.extend(extract_substitutions(body, "bash")[1])
    return "\n".join(out)


# --- substitutions de commande ---------------------------------------------------

def _matching_paren(text: str, start: int, escape: str) -> Optional[int]:
    """Indice de la parenthèse fermante correspondant à text[start] == '('."""
    depth, i, quote = 0, start, None
    while i < len(text):
        char = text[i]
        if char == escape and quote != "'":
            i += 2
            continue
        if quote:
            if char == quote:
                quote = None
        elif char in "'\"":
            quote = char
        elif char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return None


def extract_substitutions(text: str, shell: str) -> Tuple[str, List[str]]:
    """Extrait le contenu des $(…) et, en Bash, des `…`, y compris entre guillemets doubles.
    Renvoie (texte où chaque substitution est remplacée par SUBST_PLACEHOLDER, contenus)."""
    escape = "\\" if shell == "bash" else "`"
    out = []    # type: List[str]
    found = []  # type: List[str]
    i, n = 0, len(text)
    in_single = in_double = False
    while i < n:
        char = text[i]
        if in_single:
            out.append(char)
            if char == "'":
                in_single = False
            i += 1
            continue
        if char == escape and i + 1 < n:
            out.append(text[i:i + 2])
            i += 2
            continue
        if char == "'" and not in_double:
            in_single = True
        elif char == '"':
            in_double = not in_double
        elif text.startswith("$(", i):
            end = _matching_paren(text, i + 1, escape)
            if end is None:
                raise HookError("substitution « $( » non fermée")
            found.append(text[i + 2:end])
            out.append(SUBST_PLACEHOLDER)
            i = end + 1
            continue
        elif char == "`" and shell == "bash":
            end = text.find("`", i + 1)
            if end == -1:
                raise HookError("substitution « ` » non fermée")
            found.append(text[i + 1:end])
            out.append(SUBST_PLACEHOLDER)
            i = end + 1
            continue
        out.append(char)
        i += 1
    return "".join(out), found


# --- commandes qui exécutent une autre commande -------------------------------------

def _posix_shell_script(argv: List[str]) -> Optional[str]:
    """Pour « bash -c 'script' » (ou -lc, -ec…) et « su -c », renvoie le script."""
    name = command_name(argv[0])
    args = argv[1:]
    i = 0
    while i < len(args):
        arg = args[i]
        if arg == "--":
            return None
        if name == "su":
            if arg in ("-c", "--command"):
                return args[i + 1] if i + 1 < len(args) else None
            if arg.startswith("--command="):
                return arg.split("=", 1)[1]
            i += 1
            continue
        if arg in ("-o", "+o", "-O", "+O", "--rcfile", "--init-file"):
            i += 2
            continue
        if arg.startswith("-") and not arg.startswith("--") and "c" in arg[1:]:
            return args[i + 1] if i + 1 < len(args) else None
        if arg.startswith(("-", "+")):
            i += 1
            continue
        return None  # « bash script.sh » : le fichier n'est pas analysé
    return None


_PS_VALUE_OPTIONS = ("executionpolicy", "windowstyle", "workingdirectory", "wd",
        "configurationname", "outputformat", "inputformat", "version",
        "psconsolefile", "custompipename", "settingsfile")


def _powershell_script(argv: List[str]) -> Optional[str]:
    """Pour « powershell -Command … », « pwsh -c … » ou « -EncodedCommand <base64> »."""
    args = argv[1:]
    i = 0
    while i < len(args):
        arg = args[i]
        low = arg.lower()
        if len(low) > 1 and low[0] in ("-", "/"):
            key = low[1:]
            if key[0] == "c" and "command".startswith(key):
                return " ".join(args[i + 1:]) or None
            if key == "ec" or (key[0] == "e" and "encodedcommand".startswith(key)):
                if i + 1 >= len(args):
                    return None
                try:
                    return base64.b64decode(args[i + 1]).decode("utf-16-le")
                except (binascii.Error, ValueError, UnicodeDecodeError):
                    raise HookError("commande PowerShell encodée illisible")
            if key[0] == "f" and "file".startswith(key):
                return None  # script dans un fichier : non analysé
            if any(option.startswith(key) for option in _PS_VALUE_OPTIONS):
                i += 2
                continue
            i += 1
            continue
        return " ".join(args[i:])  # premier argument positionnel : exécuté comme commande
    return None


def _cmd_script(argv: List[str]) -> Optional[str]:
    """Pour « cmd /c … » ou « cmd /k … »."""
    args = argv[1:]
    for i, arg in enumerate(args):
        if arg.lower() in ("/c", "/k", "/r"):
            return " ".join(unquote(item) for item in args[i + 1:]) or None
    return None


def split_find_args(args: Sequence[str]) -> Tuple[List[str], List[str]]:
    """Sépare les points de départ de « find » de son expression."""
    i = 0
    while i < len(args):
        arg = args[i]
        if arg in ("-H", "-L", "-P") or (arg.startswith("-O") and len(arg) > 2):
            i += 1
        elif arg == "-D":
            i += 2
        else:
            break
    starts = []
    while i < len(args) and not args[i].startswith("-") and args[i] not in ("(", "!", ")", ","):
        starts.append(args[i])
        i += 1
    return starts or ["."], list(args[i:])


def _strip_wrappers(words: List[str], shell: str) -> Tuple[List[str], bool]:
    """Retire VAR=valeur, if/then/do…, sudo, env, nohup, timeout, xargs… en tête de commande."""
    i, n, via_xargs = 0, len(words), False
    while i < n:
        word = words[i]
        if shell == "bash" and _ASSIGNMENT_RE.match(word):
            i += 1
            continue
        if shell == "powershell":
            if word.startswith("$") and i + 1 < n and words[i + 1] in ("=", "+=", "-=", "??="):
                i += 2
                continue
            if _PS_ASSIGNMENT_RE.match(word):
                i += 1
                continue
        name = command_name(word)
        if name in PREFIX_WORDS:
            i += 1
            continue
        if name in WRAPPERS:
            via_xargs = via_xargs or name == "xargs"
            i += 1
            value_options = WRAPPER_VALUE_OPTIONS.get(name, set())
            positionals = WRAPPER_POSITIONALS.get(name, 0)
            while i < n:
                current = words[i]
                if current == "--":
                    i += 1
                    break
                if current.startswith("-") and len(current) > 1:
                    i += 2 if current in value_options else 1
                    continue
                if name == "env" and "=" in current:
                    i += 1
                    continue
                if positionals:
                    positionals -= 1
                    i += 1
                    continue
                break
            continue
        break
    return words[i:], via_xargs


def _expand_segment(words: List[str], redirects: List[Tuple[str, str]], cwd: Optional[str],
        shell: str, ctx: Context, depth: int, nested: bool) -> Tuple[Segment, List[Segment]]:
    """Construit le segment principal et analyse les commandes qu'il exécute lui-même."""
    argv, via_xargs = _strip_wrappers(words, shell)
    main = Segment(argv, redirects, cwd, shell, list(words), via_xargs, nested)
    extras = []  # type: List[Segment]
    if not argv:
        return main, extras
    name = main.name
    script, script_shell = None, shell
    if name in POSIX_SHELLS or name == "su":
        script, script_shell = _posix_shell_script(argv), "bash"
    elif name in POWERSHELLS:
        script, script_shell = _powershell_script(argv), "powershell"
    elif name == "cmd":
        script, script_shell = _cmd_script(argv), "powershell"
    elif name == "eval" and shell == "bash":
        script = " ".join(argv[1:])
    elif name in ("invoke-expression", "iex") and shell == "powershell":
        script = " ".join(argv[1:])
    if script:
        extras.extend(parse_command(script, script_shell, ctx, cwd, depth + 1, nested))
    if name == "find" and shell == "bash":
        extras.extend(_find_exec_segments(main, ctx, depth))
    return main, extras


def _find_exec_segments(seg: Segment, ctx: Context, depth: int) -> List[Segment]:
    """« find X -exec cmd {} ; » : analyse cmd en remplaçant {} par un élément situé sous X."""
    starts, expression = split_find_args(seg.args)
    out = []  # type: List[Segment]
    i = 0
    while i < len(expression):
        if expression[i] in ("-exec", "-execdir", "-ok", "-okdir"):
            j = i + 1
            sub = []
            while j < len(expression) and expression[j] not in (";", "+"):
                sub.append(expression[j])
                j += 1
            for start in starts:
                element = start.rstrip("/\\") + "/_"   # « _ » : un élément trouvé par find
                replaced = [word.replace("{}", element) for word in sub]
                main, extras = _expand_segment(replaced, [], seg.cwd, seg.shell, ctx, depth + 1, seg.nested)
                out.extend(extras)
                out.append(main)
            i = j
        i += 1
    return out


def _cd_target(seg: Segment, ctx: Context) -> Optional[str]:
    args = [arg for arg in seg.args if not (arg.startswith("-") and arg != "-")]
    if not args:
        return ctx.home
    if args[0] == "-":
        return None
    return ctx.resolve(args[0], seg.cwd)


class _Builder:
    """Accumule les mots d'une commande simple et suit le dossier courant."""

    def __init__(self, shell: str, ctx: Context, cwd: Optional[str], depth: int, nested: bool):
        self.shell, self.ctx, self.cwd, self.depth, self.nested = shell, ctx, cwd, depth, nested
        self.words = []       # type: List[str]
        self.redirects = []   # type: List[Tuple[str, str]]
        self.pending = None   # type: Optional[str]
        self.piped = False
        self.stack = []       # type: List[Optional[str]]
        self.segments = []    # type: List[Segment]

    def flush(self, next_piped: bool = False) -> None:
        if self.words or self.redirects:
            main, extras = _expand_segment(self.words, self.redirects, self.cwd, self.shell,
                    self.ctx, self.depth, self.nested)
            main.piped = self.piped
            self.segments.extend(extras)
            self.segments.append(main)
            if main.name in CD_COMMANDS:
                self.cwd = _cd_target(main, self.ctx)
            elif main.name in POP_COMMANDS:
                self.cwd = None
        self.words, self.redirects, self.pending = [], [], None
        self.piped = next_piped


def parse_command(command: str, shell: str, ctx: Context, cwd: Optional[str],
        depth: int = 0, nested: bool = False) -> List[Segment]:
    """Liste à plat de toutes les commandes simples que `command` peut exécuter."""
    if depth > MAX_DEPTH:
        raise HookError("commande trop imbriquée pour être analysée de façon sûre")
    if not isinstance(command, str):
        raise HookError("commande absente ou invalide")
    text = command.replace("\r\n", "\n")
    if shell == "bash":
        text = text.replace("\\\n", "")
        text = strip_heredocs(text)
    text = _FD_PREFIX_RE.sub(r"\1", text)
    text, inner_commands = extract_substitutions(text, shell)

    segments = []  # type: List[Segment]
    for inner in inner_commands:
        segments.extend(parse_command(inner, shell, ctx, cwd, depth + 1, nested=True))

    builder = _Builder(shell, ctx, cwd, depth, nested)
    for kind, token in _tokenize(text, shell):
        if kind == "op":
            if token in REDIRECT_OPS:
                builder.pending = token
            elif token in ("|", "|&"):
                builder.flush(next_piped=True)
            elif token == "(":
                builder.flush()
                builder.stack.append(builder.cwd)  # un sous-shell isole ses « cd »
            elif token == ")":
                builder.flush()
                if builder.stack:
                    builder.cwd = builder.stack.pop()
            else:
                builder.flush()
            continue
        if builder.pending is not None:
            builder.redirects.append((builder.pending, token))
            builder.pending = None
            continue
        builder.words.append(token)
    builder.flush()
    return segments + builder.segments


# =============================================================================
# 3. Arguments
# =============================================================================

def short_cluster_has(arg: str, letter: str) -> bool:
    """Vrai pour une option courte, éventuellement groupée, contenant `letter` : -rf, -fd, -uf…"""
    return arg.startswith("-") and not arg.startswith("--") and len(arg) > 1 and letter in arg[1:]


def operands(args: Sequence[str],
        value_options: Sequence[str] = ()) -> Tuple[List[str], Dict[str, List[str]]]:
    """Sépare les opérandes des options (style POSIX). Renvoie (opérandes, options -> valeurs)."""
    found = []  # type: List[str]
    named = {}  # type: Dict[str, List[str]]
    i, after_dashes = 0, False
    while i < len(args):
        arg = args[i]
        if after_dashes or arg == "-":
            found.append(arg)
        elif arg == "--":
            after_dashes = True
        elif arg.startswith("--") and "=" in arg:
            key, value = arg.split("=", 1)
            named.setdefault(key, []).append(value)
        elif arg in value_options:
            named.setdefault(arg, []).append(args[i + 1] if i + 1 < len(args) else "")
            i += 1
        elif arg.startswith("-") and len(arg) > 1:
            # « -sSLo fichier » : la dernière lettre du groupe attend une valeur
            if not arg.startswith("--") and len(arg) > 2 and ("-" + arg[-1]) in value_options:
                named.setdefault("-" + arg[-1], []).append(args[i + 1] if i + 1 < len(args) else "")
                i += 1
            named.setdefault(arg, []).append("")
        else:
            found.append(arg)
        i += 1
    return found, named


_NUMBER_RE = re.compile(r"^-\d")


def _ps_list(value: str) -> List[str]:
    return [part.strip().strip("'\"") for part in value.split(",") if part.strip()]


def _ps_param_name(key: str, names: Sequence[str]) -> Optional[str]:
    if not key:
        return None
    if key in names:
        return key
    matches = [name for name in names if name.startswith(key)]
    return matches[0] if len(matches) == 1 else None


def ps_params(args: Sequence[str],
        value_names: Sequence[str]) -> Tuple[Dict[str, List[str]], List[str]]:
    """Paramètres PowerShell (abréviations acceptées) et options cmd.exe (/s, /q).
    Renvoie (paramètres nommés -> valeurs, arguments positionnels)."""
    named = {} # type: Dict[str, List[str]]
    positionals = []  # type: List[str]
    i = 0
    while i < len(args):
        arg = args[i]
        if len(arg) > 1 and arg[0] == "-" and not _NUMBER_RE.match(arg):
            key, sep, inline = arg[1:].partition(":")
            key = key.lower()
            full = _ps_param_name(key, value_names)
            if full is not None:
                if sep:
                    value = inline
                elif i + 1 < len(args):
                    i += 1
                    value = args[i]
                else:
                    value = ""
                named.setdefault(full, []).extend(_ps_list(value))
            else:
                named.setdefault(key, []).append("")
            i += 1
            continue
        if len(arg) == 2 and arg[0] == "/" and arg[1].isalpha():
            named.setdefault(arg.lower(), []).append("")
            i += 1
            continue
        positionals.extend(_ps_list(arg))
        i += 1
    return named, positionals


def ps_switch(named: Dict[str, List[str]], full_name: str) -> bool:
    """Vrai si un interrupteur (éventuellement abrégé : -r, -rec) correspond à `full_name`."""
    return any(key and not key.startswith("/") and full_name.startswith(key) for key in named)


_GIT_VALUE_OPTIONS = frozenset({"-C", "-c", "--git-dir", "--work-tree", "--namespace",
        "--exec-path", "--config-env", "--super-prefix", "--list-cmds"})


def git_parse(args: Sequence[str]) -> Tuple[Optional[str], List[str], List[str], List[str]]:
    """Renvoie (sous-commande, arguments, dossiers -C, chemins --git-dir/--work-tree)."""
    dirs = []   # type: List[str]
    paths = []  # type: List[str]
    i = 0
    while i < len(args):
        arg = args[i]
        if arg in _GIT_VALUE_OPTIONS:
            value = args[i + 1] if i + 1 < len(args) else ""
            if arg == "-C":
                dirs.append(value)
            elif arg in ("--git-dir", "--work-tree"):
                paths.append(value)
            i += 2
            continue
        if arg.startswith(("--git-dir=", "--work-tree=")):
            paths.append(arg.split("=", 1)[1])
            i += 1
            continue
        if arg.startswith("-"):
            i += 1
            continue
        return arg.lower(), list(args[i + 1:]), dirs, paths
    return None, [], dirs, paths


STDIN_INTERPRETERS = POSIX_SHELLS | POWERSHELLS | frozenset({
    "cmd", "python", "python3", "py", "node", "perl", "ruby", "php", "iex", "invoke-expression",
})


def executes_stdin(seg: Segment) -> bool:
    """Vrai pour « … | sh », « … | python », « … | iex » : du code reçu par un tube est exécuté."""
    if not seg.piped or seg.name not in STDIN_INTERPRETERS:
        return False
    if seg.name in ("iex", "invoke-expression"):
        return not seg.args
    for arg in seg.args:
        if arg == "-" or (arg == "-s" and seg.name in POSIX_SHELLS):
            return True
        if arg.startswith("-") or (arg.startswith("/") and seg.name == "cmd"):
            continue
        return False   # un script, une commande (-c …) ou un module (-m …) est fourni
    return True


# =============================================================================
# 4. Événements, git et point d'entrée
# =============================================================================

SHELL_TOOLS = {"Bash": "bash", "PowerShell": "powershell"}


def tool_input(event: dict) -> dict:
    data = event.get("tool_input")
    if not isinstance(data, dict):
        raise HookError("tool_input absent ou invalide")
    return data


def shell_segments(event: dict, ctx: Context) -> Optional[List[Segment]]:
    """Segments de la commande si l'outil est un shell, sinon None."""
    shell = SHELL_TOOLS.get(event.get("tool_name"))
    if shell is None:
        return None
    command = tool_input(event).get("command")
    if not isinstance(command, str):
        raise HookError("commande absente de l'événement")
    return parse_command(command, shell, ctx, ctx.cwd)


def run_git(args: Sequence[str], cwd: Optional[str], timeout: float = 3.0) -> Optional[str]:
    """Lance une commande git en lecture seule pour décrire ce qui serait touché.
    core.fsmonitor est désactivé : un dépôt piégé ne peut pas faire exécuter de programme à
    travers cette commande. Renvoie la sortie, ou None en cas d'échec."""
    if not cwd or not os.path.isdir(cwd):
        return None
    env = dict(os.environ)
    env.update({"GIT_OPTIONAL_LOCKS": "0", "GIT_TERMINAL_PROMPT": "0", "LC_ALL": "C", "LANG": "C"})
    command = ["git", "-c", "core.fsmonitor=false", "-c", "core.untrackedCache=false"] + list(args)
    try:
        result = subprocess.run(command, cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL, timeout=timeout, env=env)
    except (OSError, subprocess.SubprocessError, ValueError):
        return None
    if result.returncode != 0:
        return None
    return result.stdout.decode("utf-8", "replace")


def _emit(message: str) -> None:
    data = (message.rstrip() + "\n").encode("utf-8", "replace")
    try:
        sys.stderr.buffer.write(data)
        sys.stderr.flush()
    except (AttributeError, OSError):
        pass


CheckFunction = Callable[[dict, Context], Optional[str]]


def _failure(name: str, exc: BaseException) -> str:
    return ("[project-forge · {}] Action bloquée par précaution : l'entrée n'a pas pu être "
        "analysée de façon sûre ({}: {}).".format(name, type(exc).__name__, exc))


def evaluate_event(name: str, check: CheckFunction, event: object,
        ctx: Optional[Context] = None) -> Tuple[int, str]:
    """Applique `check` à un événement déjà décodé. Renvoie (code de sortie, message)."""
    try:
        if not isinstance(event, dict):
            raise HookError("l'événement n'est pas un objet JSON")
        context = ctx if ctx is not None else Context.from_event(event)
        reason = check(event, context)
    except Exception as exc:  # échec fermé : toute erreur bloque
        return EXIT_BLOCK, _failure(name, exc)
    if reason:
        return EXIT_BLOCK, "[project-forge · {}] {}".format(name, reason)
    return EXIT_ALLOW, ""


def evaluate(name: str, check: CheckFunction, raw: bytes) -> Tuple[int, str]:
    """Applique `check` à un événement brut (octets lus sur l'entrée standard)."""
    try:
        text = raw.decode("utf-8-sig")
        if not text.strip():
            raise HookError("entrée vide")
        event = json.loads(text)
    except Exception as exc:
        return EXIT_BLOCK, _failure(name, exc)
    return evaluate_event(name, check, event)


def run_hook(name: str, check: CheckFunction) -> int:
    try:
        raw = sys.stdin.buffer.read()
    except Exception:  # entrée standard indisponible : evaluate bloquera (entrée vide)
        raw = b""
    code, message = evaluate(name, check, raw)
    if message:
        _emit(message)
    record_decision(name, code, message, raw)
    return code


# =============================================================================
# 5. Journal des actions sensibles (v0.5)
# =============================================================================
#
# Le journal garde une trace pour l'utilisateur et le skill `audit` ; il ne décide de rien.
# Toute erreur d'écriture est ignorée : la décision du hook reste exactement la même.
# Emplacement : <projet>/.claude/forge-journal/journal.jsonl, seulement si <projet>/.claude
# existe déjà. Le dossier contient son propre .gitignore (« * ») : il n'est jamais versionné.
# Une ligne JSON par décision : date (UTC), hook, decision (bloquée | autorisée), outil, cible,
# raison (blocage) ou categories (action sensible autorisée), session et agent si connus.

JOURNAL_DIR = os.path.join(".claude", "forge-journal")
JOURNAL_FILE = "journal.jsonl"
JOURNAL_ARCHIVE = "journal.1.jsonl"  # une seule archive : la précédente est remplacée
JOURNAL_MAX_BYTES = 512 * 1024
JOURNAL_FIELD_LIMIT = 300
MASK = "[masqué]"

# Secrets reconnaissables à leur forme : masqués en entier.
_SECRET_PATTERNS = [
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(?:-----END [A-Z ]*PRIVATE KEY-----|$)", re.S),
    re.compile(r"\b(?:sk|pk|rk)-[A-Za-z0-9_-]{16,}"),
    re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})"),
    re.compile(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b"),
    re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}"),
    re.compile(r"\bAIza[0-9A-Za-z_-]{30,}"),
    re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}"),  # jeton JWT
]
# Identifiants dans une adresse (https://utilisateur:motdepasse@hote).
_URL_CREDENTIALS_RE = re.compile(r"(?i)\b([a-z][a-z0-9+.-]*://)[^/\s:@]+:[^/\s@]+@")
# En-tête d'authentification (Bearer, Basic).
_AUTH_HEADER_RE = re.compile(r"(?i)\b(bearer|basic)\s+[A-Za-z0-9._~+/=-]{8,}")
# Option de commande suivie d'un secret : --password X, --token=X…
_SECRET_OPTION_RE = re.compile(r"(?i)(--?(?:password|passwd|token|secret|api-?key)[ =])(\S+)")
# « clé=valeur » ou « clé: valeur » dont la clé évoque un secret : seule la valeur est masquée.
_SECRET_ASSIGN_RE = re.compile(
    r"(?i)((?:password|passwd|pwd|secret|token|api[_-]?key|access[_-]?key|private[_-]?key|auth)"
    r"[A-Za-z0-9_-]*[\"']?\s*[:=]\s*[\"']?)([^\s\"'&;,]+)")


def redact(text: str) -> str:
    """Masque les secrets reconnaissables de `text`. Heuristique : voir SECURITY.md."""
    for pattern in _SECRET_PATTERNS:
        text = pattern.sub(MASK, text)
    text = _URL_CREDENTIALS_RE.sub(r"\1" + MASK + "@", text)
    text = _AUTH_HEADER_RE.sub(r"\1 " + MASK, text)
    text = _SECRET_OPTION_RE.sub(r"\1" + MASK, text)
    text = _SECRET_ASSIGN_RE.sub(r"\1" + MASK, text)
    return text


def _clip(text: str) -> str:
    """Masque puis tronque : dans cet ordre, une coupure ne peut pas laisser passer un secret."""
    return short(redact(text), JOURNAL_FIELD_LIMIT)


# --- actions sensibles (VISION.md, section 3) ---------------------------------

# Installateurs : commande -> sous-commandes qui installent (None : la commande installe toujours).
_INSTALLERS = {
    "pip": {"install", "download"}, "pip3": {"install", "download"}, "pipx": {"install", "run"},
    "uv": {"add", "pip", "sync", "tool"}, "poetry": {"add", "install"}, "pdm": {"add", "install"},
    "npm": {"install", "i", "add", "ci", "exec"}, "pnpm": {"install", "i", "add", "dlx"},
    "yarn": {"add", "install", "dlx"}, "bun": {"add", "install", "i", "x"},
    "npx": None, "bunx": None, "cargo": {"add", "install"}, "gem": {"install"},
    "bundle": {"add", "install"}, "go": {"get", "install"}, "composer": {"require", "install"},
    "apt": {"install"}, "apt-get": {"install"}, "dnf": {"install"}, "yum": {"install"},
    "brew": {"install"}, "choco": {"install"}, "winget": {"install"}, "scoop": {"install"},
    "install-module": None, "install-package": None,
}
_NETWORK_COMMANDS = frozenset({"curl", "wget", "invoke-webrequest", "iwr", "invoke-restmethod",
    "irm", "ssh", "scp", "sftp", "rsync", "ftp", "nc", "ncat"})
_GIT_NETWORK = frozenset({"clone", "fetch", "pull", "push", "ls-remote", "submodule"})
_WEB_TOOLS = frozenset({"WebFetch", "WebSearch"})

# Un seul hook consigne les actions sensibles autorisées, pour éviter les doublons :
# block-destructive voit toutes les commandes shell, fetch-allowlist tous les accès web.
_SENSITIVE_OWNERS = {
    "block-destructive": frozenset(SHELL_TOOLS),
    "fetch-allowlist": _WEB_TOOLS,
}


def _first_word(args: Sequence[str]) -> str:
    for arg in args:
        if not arg.startswith("-"):
            return arg.lower()
    return ""


def _segment_category(seg: Segment) -> Optional[str]:
    """Catégorie sensible d'une commande simple (reseau, dependance, adoption-skill) ou None."""
    name, args = seg.name, list(seg.args)
    words = [command_name(arg) for arg in args]
    if "forge_tool.py" in words and "adopt" in words:
        return "adoption-skill"
    if "forge_quarantine.py" in words and "fetch" in words:
        return "reseau"
    if (name.startswith("python") or name == "py") and "-m" in args:
        index = args.index("-m")
        if index + 1 < len(args):
            name, args = command_name(args[index + 1]), args[index + 2:]
    if name in _INSTALLERS:
        subcommands = _INSTALLERS[name]
        if subcommands is None or _first_word(args) in subcommands:
            return "dependance"
    if name in _NETWORK_COMMANDS:
        return "reseau"
    if name == "git" and git_parse(args)[0] in _GIT_NETWORK:
        return "reseau"
    return None


def sensitive_categories(event: dict, ctx: Context) -> List[str]:
    """Catégories sensibles d'une action, sans doublon et dans l'ordre d'apparition."""
    if event.get("tool_name") in _WEB_TOOLS:
        return ["reseau"]
    found = []  # type: List[str]
    for seg in shell_segments(event, ctx) or []:
        category = _segment_category(seg)
        if category and category not in found:
            found.append(category)
    return found


# --- écriture -----------------------------------------------------------------

_TARGET_KEYS = ("command", "file_path", "notebook_path", "path", "url", "query", "pattern")


def _event_target(event: dict) -> str:
    """Ce que l'action vise : commande, fichier, adresse, ou agent lancé."""
    data = event.get("tool_input")
    if not isinstance(data, dict):
        return ""
    if event.get("tool_name") in ("Agent", "Task"):
        return " · ".join(str(data[key]) for key in ("subagent_type", "model", "description")
            if isinstance(data.get(key), str) and data[key])
    for key in _TARGET_KEYS:
        value = data.get(key)
        if isinstance(value, str) and value:
            return value
    return ""


def journal_entry(name: str, decision: str, event: dict, reason: str = "",
        categories: Sequence[str] = ()) -> dict:
    """Une ligne du journal. Tout texte venant de l'événement est masqué puis tronqué."""
    entry = {
        "date": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "hook": name,
        "decision": decision,
        "outil": short(str(event.get("tool_name") or "?"), 60),
        "cible": _clip(_event_target(event)),
    }
    if reason:
        entry["raison"] = _clip(reason)
    if categories:
        entry["categories"] = list(categories)
    for key, field in (("session_id", "session"), ("agent_type", "agent")):
        value = event.get(key)
        if isinstance(value, str) and value:
            entry[field] = short(value, 80)
    return entry


def write_journal(project_dir: str, entry: dict) -> bool:
    """Ajoute `entry` au journal du projet. Ne lève jamais d'exception ; renvoie True si écrit."""
    try:
        claude_dir = os.path.join(project_dir, ".claude")
        if os.path.islink(claude_dir) or not os.path.isdir(claude_dir):
            return False  # projet non initialisé (ou .claude piégé) : rien n'est créé
        folder = os.path.join(project_dir, JOURNAL_DIR)
        if os.path.islink(folder):
            return False  # un lien pourrait faire écrire hors du projet
        if not os.path.isdir(folder):
            os.mkdir(folder)
        ignore = os.path.join(folder, ".gitignore")
        if not os.path.lexists(ignore):
            with open(ignore, "w", encoding="utf-8", newline="\n") as handle:
                handle.write("# Journal local de project-forge : jamais versionné.\n*\n")
        path = os.path.join(folder, JOURNAL_FILE)
        if os.path.islink(path):
            return False
        if os.path.isfile(path) and os.path.getsize(path) >= JOURNAL_MAX_BYTES:
            archive = os.path.join(folder, JOURNAL_ARCHIVE)
            if os.path.islink(archive):
                return False
            os.replace(path, archive)
        line = json.dumps(entry, ensure_ascii=False, sort_keys=True) + "\n"
        with open(path, "a", encoding="utf-8", newline="\n") as handle:
            handle.write(line)
        return True
    except Exception:  # le journal ne doit jamais changer la décision du hook
        return False


def record_decision(name: str, code: int, message: str, raw: bytes) -> bool:
    """Consigne un blocage, ou une action sensible autorisée par le hook qui en a la charge.
    N'échoue jamais ; renvoie True si une ligne a été écrite."""
    try:
        try:
            event = json.loads(raw.decode("utf-8-sig"))
        except Exception:
            event = None
        if not isinstance(event, dict):
            event = {}  # événement illisible : le blocage est tout de même consigné
        ctx = Context.from_event(event)
        if code != EXIT_ALLOW:
            prefix = "[project-forge · {}] ".format(name)
            reason = message[len(prefix):] if message.startswith(prefix) else message
            return write_journal(ctx.project_dir, journal_entry(name, "bloquée", event, reason=reason))
        if event.get("tool_name") not in _SENSITIVE_OWNERS.get(name, ()):
            return False
        categories = sensitive_categories(event, ctx)
        if not categories:
            return False
        return write_journal(ctx.project_dir, journal_entry(name, "autorisée", event,
            categories=categories))
    except Exception:  # projet inconnu, commande illisible… : rien à consigner
        return False
