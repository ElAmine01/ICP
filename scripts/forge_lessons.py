#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
forge_lessons : seule porte d'écriture de .claude/lessons.md (v0.5).

Python standard uniquement (3.8+). La mémoire du projet ne doit contenir que des leçons tirées
des corrections de l'utilisateur et des échecs constatés (VISION.md, « Une mémoire protégée »).
Trois garanties, sans modèle de langage :
  - confine-to-project bloque toute écriture directe de Claude dans .claude/lessons.md : ce
   script est le seul chemin d'écriture prévu ;
  - le modèle de settings.json met ses commandes d'écriture dans « ask » : Claude Code demande
   l'accord de l'utilisateur à chaque leçon ajoutée ou modifiée ;
  - chaque champ est contrôlé : origine admise, preuve obligatoire, longueur bornée, secrets
   masqués, et refus des adresses et des motifs bloquants du scanner de quarantaine.

Sous-commandes :
  init      crée .claude/lessons.md depuis le modèle du plugin (jamais d'écrasement) ;
  add       ajoute une leçon (statut « active », ou « à-vérifier » pour un échec sans preuve
   du journal) et numérote L-001, L-002… ;
  status    change le statut d'une leçon (active, à-vérifier, archivée) ; rien n'est supprimé ;
  reviewed  inscrit la date de la dernière revue par le skill audit ;
  lint      contrôle le fichier, en lecture seule (code 1 s'il y a un problème) ;
  failures  liste, en lecture seule, les derniers blocages du journal avec leur référence.

Usage : python3 forge_lessons.py <sous-commande> --project <dossier> [options]
  add --origin correction-utilisateur|echec-constate --title "…" --proof "…" --context "…"
   --lesson "…" [--applied "…"] [--journal <référence donnée par failures>]
  status --id L-003 --status archivée
Codes de sortie : 0 = fait / conforme, 1 = refusé ou problèmes trouvés, 2 = erreur d'utilisation.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import re
import sys
import unicodedata
from typing import Dict, List, Optional, Tuple

SCRIPTS = os.path.dirname(os.path.abspath(__file__))
DEFAULT_PLUGIN_ROOT = os.path.dirname(SCRIPTS)
sys.path.insert(0, os.path.join(DEFAULT_PLUGIN_ROOT, "hooks", "lib"))
import forge_common as fc  # noqa: E402  masquage des secrets, journal
import forge_quarantine as fq  # noqa: E402  motifs bloquants du scanner
import forge_tool as ft  # noqa: E402  lecture/écriture, empreintes, forge.lock.json

LESSONS_REL = ".claude/lessons.md"
TEMPLATE_REL = "skills/generate/templates/lessons.md"
ORIGINS = ("correction-utilisateur", "echec-constate")
STATUSES = ("active", "à-vérifier", "archivée")
SECTIONS = (("active", "## Leçons actives"), ("à-vérifier", "## À vérifier"), ("archivée", "## Archivées"))
EMPTY = {"active": "_Aucune leçon pour le moment._", "à-vérifier": "_Aucune._", "archivée": "_Aucune._"}
# Champs d'une leçon, dans l'ordre du fichier : (clé, libellé, longueur maximale).
FIELDS = (("date", "Date", 10), ("origin", "Origine", 30), ("proof", "Preuve", 400),
        ("context", "Contexte", 300), ("lesson", "Leçon", 400), ("applied", "Appliquée dans", 200),
        ("journal", "Journal", 12), ("status", "Statut", 12))
LABELS = {label: key for key, label, _limit in FIELDS}
REQUIRED = ("date", "origin", "proof", "context", "lesson", "applied", "status")
TITLE_LIMIT = 80
HEADING_RE = re.compile(r"^### (L-\d{3,}) — (.*)$")
FIELD_RE = re.compile(r"^- ([^:]+?) : (.*)$")
ID_RE = re.compile(r"^L-\d{3,}$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
REVIEW_RE = re.compile(r"(dernière revue par `audit` : )(\S+)")
REF_RE = re.compile(r"^[0-9a-f]{12}$")
SCHEME_RE = re.compile(r"\b[a-z][a-z0-9+.-]*://|\bwww\.", re.I)
FAILURES_SHOWN = 20


class LessonError(Exception):
    """Leçon ou fichier refusé ; le message dit pourquoi."""


# =============================================================================================
# Lecture et écriture du fichier
# =============================================================================================

def lessons_path(project: str) -> str:
    return os.path.join(project, *LESSONS_REL.split("/"))


def parse(text: str) -> Tuple[str, List[dict], List[str]]:
    """(en-tête, leçons, anomalies). L'en-tête est tout ce qui précède « ## Leçons actives »."""
    marker = "\n" + SECTIONS[0][1] + "\n"
    index = text.find(marker)
    if index < 0:
        raise LessonError("section « {} » introuvable dans {}".format(SECTIONS[0][1], LESSONS_REL))
    header, body = text[:index + 1], text[index + 1:]
    lessons, anomalies, current = [], [], None
    headings = {title for _status, title in SECTIONS}
    for number, line in enumerate(body.split("\n"), header.count("\n") + 1):
        line = line.rstrip("\r")
        heading = HEADING_RE.match(line)
        if heading:
            current = {"id": heading.group(1), "title": heading.group(2), "fields": {}, "line": number}
            lessons.append(current)
            continue
        if not line.strip() or line in headings or line in EMPTY.values():
            continue
        field = FIELD_RE.match(line)
        if current is not None and field and field.group(1) in LABELS:
            key = LABELS[field.group(1)]
            if key in current["fields"]:
                anomalies.append("ligne {} : champ « {} » en double dans {}".format(number, field.group(1), current["id"]))
            current["fields"][key] = field.group(2)
            continue
        anomalies.append("ligne {} : texte hors du format d'une leçon".format(number))
    return header, lessons, anomalies


def render(header: str, lessons: List[dict]) -> str:
    parts = [header.rstrip("\n") + "\n"]
    for status, title in SECTIONS:
        parts.append("\n" + title + "\n\n")
        chosen = [lesson for lesson in lessons if lesson["fields"].get("status") == status]
        blocks = ["### {} — {}\n".format(lesson["id"], lesson["title"]) + "".join(
                "- {} : {}\n".format(label, lesson["fields"][key])
                for key, label, _limit in FIELDS if key in lesson["fields"]) for lesson in chosen]
        parts.append("\n".join(blocks) if blocks else EMPTY[status] + "\n")
    return "".join(parts).rstrip("\n") + "\n"


def load(project: str) -> Tuple[str, List[dict], List[str]]:
    path = lessons_path(project)
    if os.path.islink(path) or not os.path.isfile(path):
        raise LessonError("{} absent (à créer avec : forge_lessons.py init)".format(LESSONS_REL))
    return parse(ft.read_text(path))


def save(project: str, header: str, lessons: List[dict]) -> None:
    """Réécrit le fichier puis met à jour son empreinte dans forge.lock.json : une modification
    faite par un autre chemin reste visible pour « forge_tool.py check »."""
    path = lessons_path(project)
    if os.path.islink(path):
        raise LessonError("{} est un lien symbolique : refusé".format(LESSONS_REL))
    temporary = path + ".tmp"
    ft.write_text(temporary, render(header, lessons))
    os.replace(temporary, path)
    lock_path = os.path.join(project, ".claude", "forge.lock.json")
    lock = ft.read_json(lock_path)
    if isinstance(lock, dict):
        for entry in lock.get("entries", []):
            if isinstance(entry, dict) and entry.get("path") == LESSONS_REL:
                entry["sha256"] = ft.sha256_file(path)
        ft.write_json(lock_path, lock)


# =============================================================================================
# Contrôle d'un champ
# =============================================================================================

def text_problems(value: str) -> List[str]:
    """Raisons de refuser un texte destiné à la mémoire. Ne recopie jamais le texte trouvé."""
    problems = []
    if "\n" in value or "\r" in value:
        problems.append("retour à la ligne")
    if "{{" in value or "<!--" in value:
        problems.append("balise de modèle ou commentaire HTML")
    report = fq.Report()
    fq.scan_characters("champ", 1, value, report)
    normalized = "".join(ch for ch in unicodedata.normalize("NFKC", value)
            if unicodedata.category(ch) != "Cf").casefold()
    if SCHEME_RE.search(normalized):
        problems.append("adresse web : une leçon ne vient jamais d'un contenu externe")
    for rule, severity, pattern, _detail in fq.LINE_RULES_C:
        if severity == fq.BLOCKING and pattern.search(normalized):
            report.add(rule, severity, "champ", 1, "")
    for rule, severity, pattern, _detail in fq.RAW_RULES_C:
        if severity == fq.BLOCKING and pattern.search(value):
            report.add(rule, severity, "champ", 1, "")
    problems += sorted({"motif bloquant du scanner : " + f["rule"] for f in report.findings
            if f["severity"] == fq.BLOCKING})
    if any(pattern.search(value) for pattern in ft.SECRET_PATTERNS):
        problems.append("valeur qui ressemble à un secret")
    return problems


def clean_field(name: str, value: Optional[str], limit: int) -> str:
    value = fc.redact((value or "").strip())  # masque d'abord, puis contrôle
    if not value:
        raise LessonError("champ « {} » obligatoire".format(name))
    if len(value) > limit:
        raise LessonError("champ « {} » trop long ({} caractères, maximum {})".format(name, len(value), limit))
    problems = text_problems(value)
    if problems:
        raise LessonError("champ « {} » refusé : {}".format(name, ", ".join(problems)))
    return value


# =============================================================================================
# Journal : preuves d'échec
# =============================================================================================

def journal_ref(line: str) -> str:
    return hashlib.sha256(line.strip().encode("utf-8")).hexdigest()[:12]


def journal_failures(project: str) -> List[Tuple[str, dict]]:
    """(référence, entrée) des blocages du journal, du plus ancien au plus récent."""
    folder = os.path.join(project, fc.JOURNAL_DIR)
    found = []
    for name in (fc.JOURNAL_ARCHIVE, fc.JOURNAL_FILE):
        path = os.path.join(folder, name)
        if os.path.islink(path) or not os.path.isfile(path):
            continue
        for line in ft.read_text(path).splitlines():
            try:
                entry = json.loads(line)
            except ValueError:
                continue
            if isinstance(entry, dict) and entry.get("decision") == "bloquée":
                found.append((journal_ref(line), entry))
    return found


# =============================================================================================
# Sous-commandes
# =============================================================================================

def init(project: str, plugin_root: str) -> str:
    path = lessons_path(project)
    if os.path.lexists(path):
        raise LessonError("{} existe déjà : il n'est jamais écrasé".format(LESSONS_REL))
    text = ft.read_text(os.path.join(plugin_root, *TEMPLATE_REL.split("/")))
    text = text.replace("{{forge_version}}", ft.plugin_version(plugin_root))
    text = text.replace("{{date_iso | jamais}}", "jamais")
    if "{{" in text:
        raise LessonError("modèle {} : placeholder inconnu".format(TEMPLATE_REL))
    parse(text)  # le modèle doit avoir le bon format
    ft.write_text(path, text)
    return LESSONS_REL


def next_id(lessons: List[dict]) -> str:
    numbers = [int(lesson["id"][2:]) for lesson in lessons]
    return "L-{:03d}".format(max(numbers, default=0) + 1)


def add(project: str, origin: str, title: str, proof: str, context: str, lesson: str,
        applied: Optional[str] = None, journal: Optional[str] = None,
        today: Optional[str] = None) -> dict:
    if origin not in ORIGINS:
        raise LessonError("origine « {} » refusée : seules {} sont admises".format(origin, " et ".join(ORIGINS)))
    header, lessons, anomalies = load(project)
    if anomalies:
        raise LessonError("{} mal formé ({}) : lancer forge_lessons.py lint".format(LESSONS_REL, anomalies[0]))
    fields = {"date": today or datetime.date.today().isoformat(), "origin": origin,
        "proof": clean_field("preuve", proof, 400), "context": clean_field("contexte", context, 300),
        "lesson": clean_field("leçon", lesson, 400),
        "applied": clean_field("appliquée dans", applied or "aucun", 200)}
    status = "active"
    if journal:
        if origin != "echec-constate":
            raise LessonError("--journal ne s'emploie qu'avec l'origine echec-constate")
        if not REF_RE.match(journal) or journal not in {ref for ref, _ in journal_failures(project)}:
            raise LessonError("référence de journal introuvable : voir forge_lessons.py failures")
        fields["journal"] = journal
    elif origin == "echec-constate":
        status = "à-vérifier"  # échec sans trace vérifiable : l'utilisateur confirme plus tard
    fields["status"] = status
    entry = {"id": next_id(lessons), "title": clean_field("titre", title, TITLE_LIMIT), "fields": fields}
    save(project, header, lessons + [entry])
    return entry


def set_status(project: str, ident: str, status: str) -> dict:
    if status not in STATUSES:
        raise LessonError("statut « {} » inconnu : {}".format(status, ", ".join(STATUSES)))
    header, lessons, anomalies = load(project)
    if anomalies:
        raise LessonError("{} mal formé ({}) : lancer forge_lessons.py lint".format(LESSONS_REL, anomalies[0]))
    for lesson in lessons:
        if lesson["id"] == ident:
            lesson["fields"]["status"] = status
            save(project, header, lessons)
            return lesson
    raise LessonError("leçon {} introuvable".format(ident))


def mark_reviewed(project: str, today: Optional[str] = None) -> str:
    header, lessons, anomalies = load(project)
    if anomalies:
        raise LessonError("{} mal formé ({}) : lancer forge_lessons.py lint".format(LESSONS_REL, anomalies[0]))
    today = today or datetime.date.today().isoformat()
    if not REVIEW_RE.search(header):
        raise LessonError("ligne « dernière revue par `audit` » introuvable dans l'en-tête")
    save(project, REVIEW_RE.sub(lambda m: m.group(1) + today, header, count=1), lessons)
    return today


def lint(project: str) -> List[str]:
    """Problèmes du fichier ; liste vide = conforme. Lecture seule."""
    try:
        _header, lessons, problems = load(project)
    except LessonError as exc:
        return [str(exc)]
    refs = None
    seen = set()
    for lesson in lessons:
        ident, fields = lesson["id"], lesson["fields"]
        where = "{} (ligne {})".format(ident, lesson["line"])
        if ident in seen:
            problems.append("{} : identifiant en double".format(where))
        seen.add(ident)
        for key in REQUIRED:
            if not fields.get(key):
                problems.append("{} : champ « {} » absent".format(where, dict((k, l) for k, l, _ in FIELDS)[key]))
        if fields.get("origin") and fields["origin"] not in ORIGINS:
            problems.append("{} : origine non admise (à passer en à-vérifier ou archivée)".format(where))
        if fields.get("status") and fields["status"] not in STATUSES:
            problems.append("{} : statut inconnu".format(where))
        if fields.get("date") and not DATE_RE.match(fields["date"]):
            problems.append("{} : date invalide".format(where))
        if fields.get("status") == "active" and fields.get("origin") == "echec-constate" and not fields.get("journal"):
            problems.append("{} : échec actif sans référence au journal (confirmé par l'utilisateur ?)".format(where))
        if fields.get("journal"):
            if refs is None:
                refs = {ref for ref, _ in journal_failures(project)}
            if fields["journal"] not in refs:
                problems.append("{} : entrée de journal introuvable (journal tourné ou modifié)".format(where))
        for key, label, limit in FIELDS:
            value = fields.get(key, "")
            if len(value) > limit:
                problems.append("{} : champ « {} » trop long".format(where, label))
            found = text_problems(value) if key in ("proof", "context", "lesson", "applied") else []
            if found:
                problems.append("{} : champ « {} » : {}".format(where, label, ", ".join(found)))
        found = text_problems(lesson["title"])
        if found or len(lesson["title"]) > TITLE_LIMIT:
            problems.append("{} : titre refusé : {}".format(where, ", ".join(found) or "trop long"))
    return problems


# =============================================================================================
# Point d'entrée
# =============================================================================================

def main(argv: Optional[List[str]] = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(prog="forge_lessons",
            description="Seule porte d'écriture de .claude/lessons.md.")
    parser.add_argument("command", choices=("init", "add", "status", "reviewed", "lint", "failures"))
    parser.add_argument("--project", required=True, help="dossier du projet")
    parser.add_argument("--plugin-root", default=DEFAULT_PLUGIN_ROOT, help="racine du plugin")
    for option in ("origin", "title", "proof", "context", "lesson", "applied", "journal", "id", "status"):
        parser.add_argument("--" + option)
    args = parser.parse_args(argv)
    try:
        project = ft.project_dir(args.project)
        if args.command == "lint":
            problems = lint(project)
            for problem in problems:
                print("PROBLÈME : " + problem)
            print("{} problème(s)".format(len(problems)))
            return 1 if problems else 0
        if args.command == "failures":
            failures = journal_failures(project)
            for ref, entry in failures[-FAILURES_SHOWN:]:
                print("{}  {}  {}  {}  {}".format(ref, entry.get("date", "?"), entry.get("hook", "?"),
                    entry.get("outil", "?"), fc.short(str(entry.get("raison", "")), 120)))
            print("{} blocage(s) au journal".format(len(failures)))
            return 0
        if args.command == "init":
            print("créé : " + init(project, os.path.realpath(args.plugin_root)))
        elif args.command == "add":
            entry = add(project, args.origin or "", args.title, args.proof, args.context, args.lesson,
                    args.applied, args.journal)
            print("ajoutée : {} ({})".format(entry["id"], entry["fields"]["status"]))
        elif args.command == "status":
            lesson = set_status(project, args.id or "", args.status or "")
            print("{} : {}".format(lesson["id"], lesson["fields"]["status"]))
        else:
            print("revue enregistrée : " + mark_reviewed(project))
        return 0
    except LessonError as exc:
        print("REFUSÉ : {}".format(exc), file=sys.stderr)
        return 1
    except (ft.ForgeError, OSError) as exc:
        print("ERREUR : {}".format(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
