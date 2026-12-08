# -*- coding: utf-8 -*-
"""
Tests du hook fetch-allowlist (WebFetch et WebSearch). Aucun accès réseau : le hook ne fait que
comparer des URL. Les messages d'échec ne citent que l'étiquette du cas.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOOKS = os.path.join(ROOT, "hooks")
sys.path.insert(0, os.path.join(HOOKS, "lib"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import fetch_allowlist as fa  # noqa: E402
import forge_common as fc  # noqa: E402
from test_hooks import find_bash  # noqa: E402

BLOCK, ALLOW = fc.EXIT_BLOCK, fc.EXIT_ALLOW
P = "project-forge:"
SCOUT = P + "scout"
RESEARCHER = P + "researcher"
PROFILE = ("# Profil du projet\n\n| Id | Question | Réponse | Source |\n|---|---|---|---|\n"
        "| [projet.type] | Type | web back / API | analyse : package.json |\n"
        "| [skills.catalogues] | Catalogues ? | https://github.com/anthropics/skills, "
        "https://gitlab.com/team/catalog/ | entretien |\n")


def fetch(url, caller=None, tool="WebFetch"):
    data = {"url": url, "prompt": "Liste les skills."} if tool == "WebFetch" else {"query": url}
    event = {"hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": data,
            "session_id": "test"}
    if caller is not None:
        event["agent_id"] = "agent-1"
        event["agent_type"] = caller
    return event


GH = "https://github.com/anthropics/skills"
API = "https://api.github.com"
CASES = [
    # --- scout : sous un catalogue approuvé --------------------------------------------------
    ("scout-catalogue", fetch(GH, SCOUT), ALLOW),
    ("scout-catalogue-slash", fetch(GH + "/", SCOUT), ALLOW),
    ("scout-sous-dossier", fetch(GH + "/tree/main/skills/pdf", SCOUT), ALLOW),
    ("scout-casse", fetch("https://GitHub.com/Anthropics/Skills/blob/main/README.md", SCOUT), ALLOW),
    ("scout-parametres", fetch(GH + "?tab=readme-ov-file", SCOUT), ALLOW),
    ("scout-raw", fetch("https://raw.githubusercontent.com/anthropics/skills/main/skills/pdf/SKILL.md", SCOUT), ALLOW),
    ("scout-api", fetch("https://api.github.com/repos/anthropics/skills/contents/skills", SCOUT), ALLOW),
    ("scout-gitlab", fetch("https://gitlab.com/team/catalog/-/raw/main/index.md", SCOUT), ALLOW),
    ("scout-appelant-casse", fetch(GH, "Project-Forge:Scout"), ALLOW),
    # --- scout : hors catalogue ou URL piégée -------------------------------------------------
    ("autre-depot", fetch("https://github.com/attacker/skills", SCOUT), BLOCK),
    ("depot-prefixe", fetch("https://github.com/anthropics/skills-evil", SCOUT), BLOCK),
    ("proprietaire-seul", fetch("https://github.com/anthropics", SCOUT), BLOCK),
    ("hote-seul", fetch("https://github.com/", SCOUT), BLOCK),
    ("sous-domaine-piege", fetch("https://github.com.evil.example/anthropics/skills", SCOUT), BLOCK),
    ("sous-domaine", fetch("https://evil.github.com/anthropics/skills", SCOUT), BLOCK),
    ("http", fetch("http://github.com/anthropics/skills", SCOUT), BLOCK),
    ("identifiants", fetch("https://github.com@evil.example/anthropics/skills", SCOUT), BLOCK),
    ("identifiants-2", fetch("https://user:pw@github.com/anthropics/skills", SCOUT), BLOCK),
    ("remontee", fetch(GH + "/../../attacker/x", SCOUT), BLOCK),
    ("remontee-encodee", fetch(GH + "/%2e%2e/%2E%2E/attacker/x", SCOUT), BLOCK),
    ("slash-encode", fetch("https://github.com/anthropics%2fskills", SCOUT), BLOCK),
    ("antislash", fetch(GH + "\\..\\..\\attacker", SCOUT), BLOCK),
    ("double-slash", fetch("https://github.com//anthropics/skills", SCOUT), BLOCK),
    ("port", fetch("https://github.com:8443/anthropics/skills", SCOUT), BLOCK),
    ("homoglyphe", fetch("https://g\u0456thub.com/anthropics/skills", SCOUT), BLOCK),
    ("point-final", fetch("https://github.com./anthropics/skills", SCOUT), BLOCK),
    ("espace", fetch(GH + " https://evil.example/", SCOUT), BLOCK),
    ("raw-autre-depot", fetch("https://raw.githubusercontent.com/attacker/skills/main/x", SCOUT), BLOCK),
    ("api-autre", fetch("https://api.github.com/users/anthropics", SCOUT), BLOCK),
    ("ftp", fetch("ftp://github.com/anthropics/skills", SCOUT), BLOCK),
    ("javascript", fetch("javascript:alert(1)", SCOUT), BLOCK),
    ("scout-websearch", fetch("skills react", SCOUT, "WebSearch"), BLOCK),
    # --- researcher : recherche web encadrée -------------------------------------------------
    ("researcher-websearch", fetch("github repo reverse engineer claude", RESEARCHER, "WebSearch"), ALLOW),
    ("researcher-websearch-casse", fetch("github repo roblox claude", "Project-Forge:Researcher", "WebSearch"), ALLOW),
    ("researcher-websearch-vide", fetch("   ", RESEARCHER, "WebSearch"), BLOCK),
    ("researcher-websearch-longue", fetch("x" * 201, RESEARCHER, "WebSearch"), BLOCK),
    ("researcher-websearch-secret", fetch("roblox token=ghp_abcdefghijklmnop", RESEARCHER, "WebSearch"), BLOCK),
    ("researcher-websearch-mot-de-passe", fetch("blender password: hunter22", RESEARCHER, "WebSearch"), BLOCK),
    ("researcher-websearch-cle-privee", fetch("-----BEGIN RSA PRIVATE KEY----- x", RESEARCHER, "WebSearch"), BLOCK),
    ("researcher-websearch-identifiants-url", fetch("https://user:pw@example.com repo", RESEARCHER, "WebSearch"), BLOCK),
    ("researcher-websearch-retour-ligne", fetch("roblox\nclaude", RESEARCHER, "WebSearch"), BLOCK),
    ("researcher-websearch-invisible", fetch("roblox​claude", RESEARCHER, "WebSearch"), BLOCK),
    ("researcher-websearch-bidi", fetch("roblox ‮ claude", RESEARCHER, "WebSearch"), BLOCK),
    ("researcher-websearch-non-texte", fetch(None, RESEARCHER, "WebSearch"), BLOCK),
    # --- researcher : métadonnées GitHub seulement -------------------------------------------
    ("researcher-fiche-depot", fetch(API + "/repos/morluto/rea", RESEARCHER), ALLOW),
    ("researcher-fiche-depot-slash", fetch(API + "/repos/Roblox/studio-rust-mcp-server/", RESEARCHER), ALLOW),
    ("researcher-recherche-depots", fetch(API + "/search/repositories?q=topic:agent-skills+reverse&sort=stars&order=desc&per_page=20", RESEARCHER), ALLOW),
    ("researcher-recherche-encodee", fetch(API + "/search/repositories?q=github%20repo%20roblox", RESEARCHER), ALLOW),
    ("researcher-contenu-depot", fetch(API + "/repos/morluto/rea/contents/README.md", RESEARCHER), BLOCK),
    ("researcher-arbre-depot", fetch(API + "/repos/morluto/rea/git/trees/main?recursive=1", RESEARCHER), BLOCK),
    ("researcher-readme", fetch(API + "/repos/morluto/rea/readme", RESEARCHER), BLOCK),
    ("researcher-fiche-parametre", fetch(API + "/repos/morluto/rea?x=1", RESEARCHER), BLOCK),
    ("researcher-fiche-fragment", fetch(API + "/repos/morluto/rea#x", RESEARCHER), BLOCK),
    ("researcher-nom-piege", fetch(API + "/repos/morluto/..", RESEARCHER), BLOCK),
    ("researcher-nom-encode", fetch(API + "/repos/morluto/rea%2fcontents", RESEARCHER), BLOCK),
    ("researcher-utilisateur", fetch(API + "/users/morluto", RESEARCHER), BLOCK),
    ("researcher-recherche-code", fetch(API + "/search/code?q=password", RESEARCHER), BLOCK),
    ("researcher-recherche-sans-q", fetch(API + "/search/repositories?sort=stars", RESEARCHER), BLOCK),
    ("researcher-recherche-deux-q", fetch(API + "/search/repositories?q=a&q=b", RESEARCHER), BLOCK),
    ("researcher-recherche-autre-param", fetch(API + "/search/repositories?q=a&callback=x", RESEARCHER), BLOCK),
    ("researcher-recherche-secret", fetch(API + "/search/repositories?q=token%3Dghp_abcdefghijklmnop", RESEARCHER), BLOCK),
    ("researcher-recherche-longue", fetch(API + "/search/repositories?q=" + "x" * 201, RESEARCHER), BLOCK),
    ("researcher-github-page", fetch("https://github.com/morluto/rea", RESEARCHER), BLOCK),
    ("researcher-raw", fetch("https://raw.githubusercontent.com/morluto/rea/main/README.md", RESEARCHER), BLOCK),
    ("researcher-article", fetch("https://www.mindstudio.ai/blog/reverse-engineer-anything-github-tool", RESEARCHER), BLOCK),
    ("researcher-sous-domaine-piege", fetch("https://api.github.com.evil.example/repos/morluto/rea", RESEARCHER), BLOCK),
    ("researcher-http", fetch("http://api.github.com/repos/morluto/rea", RESEARCHER), BLOCK),
    ("researcher-identifiants", fetch("https://x:y@api.github.com/repos/morluto/rea", RESEARCHER), BLOCK),
    ("researcher-catalogue-scout", fetch(GH, RESEARCHER), BLOCK),
    # --- researcher : index de skills.sh (recherche seulement) ------------------------------
    ("researcher-skills-sh", fetch("https://skills.sh/api/search?q=reverse%20engineering", RESEARCHER), ALLOW),
    ("researcher-skills-sh-owner", fetch("https://skills.sh/api/search?q=ghidra&owner=trailofbits", RESEARCHER), ALLOW),
    ("researcher-skills-sh-casse", fetch("https://Skills.SH/api/search?q=roblox", RESEARCHER), ALLOW),
    ("researcher-skills-sh-sans-q", fetch("https://skills.sh/api/search?owner=x", RESEARCHER), BLOCK),
    ("researcher-skills-sh-deux-q", fetch("https://skills.sh/api/search?q=a&q=b", RESEARCHER), BLOCK),
    ("researcher-skills-sh-deux-owner", fetch("https://skills.sh/api/search?q=a&owner=x&owner=y", RESEARCHER), BLOCK),
    ("researcher-skills-sh-owner-piege", fetch("https://skills.sh/api/search?q=a&owner=../x", RESEARCHER), BLOCK),
    ("researcher-skills-sh-autre-param", fetch("https://skills.sh/api/search?q=a&limit=5", RESEARCHER), BLOCK),
    ("researcher-skills-sh-secret", fetch("https://skills.sh/api/search?q=token%3Dghp_abcdefghijklmnop", RESEARCHER), BLOCK),
    ("researcher-skills-sh-longue", fetch("https://skills.sh/api/search?q=" + "x" * 201, RESEARCHER), BLOCK),
    ("researcher-skills-sh-fiche", fetch("https://skills.sh/vercel-labs/skills/find-skills", RESEARCHER), BLOCK),
    ("researcher-skills-sh-api-v1", fetch("https://skills.sh/api/v1/skills/search?q=a", RESEARCHER), BLOCK),
    ("researcher-skills-sh-audit", fetch("https://skills.sh/api/v1/skills/audit/o/r/s", RESEARCHER), BLOCK),
    ("researcher-skills-sh-fragment", fetch("https://skills.sh/api/search?q=a#x", RESEARCHER), BLOCK),
    ("researcher-skills-sh-http", fetch("http://skills.sh/api/search?q=a", RESEARCHER), BLOCK),
    ("researcher-skills-sh-sous-domaine", fetch("https://api.skills.sh/api/search?q=a", RESEARCHER), BLOCK),
    ("researcher-skills-sh-imitation", fetch("https://skills.sh.evil.example/api/search?q=a", RESEARCHER), BLOCK),
    ("scout-pas-de-skills-sh", fetch("https://skills.sh/api/search?q=a", SCOUT), BLOCK),
    ("scout-pas-de-metadonnees-libres", fetch(API + "/search/repositories?q=x", SCOUT), BLOCK),
    # --- autres agents du plugin : aucun accès réseau ---------------------------------------
    ("explorer-catalogue", fetch(GH, P + "explorer"), BLOCK),
    ("security-catalogue", fetch(GH, P + "security"), BLOCK),
    ("generator-websearch", fetch("x", P + "generator", "WebSearch"), BLOCK),
    ("explorer-casse", fetch(GH, "Project-Forge:Explorer"), BLOCK),
    # --- non concernés : permissions habituelles ---------------------------------------------
    ("principal-webfetch", fetch("https://evil.example/"), ALLOW),
    ("principal-websearch", fetch("n'importe quoi", tool="WebSearch"), ALLOW),
    ("agent-utilisateur", fetch("https://evil.example/", "code-reviewer"), ALLOW),
    ("agent-type-sans-id", dict(fetch("https://evil.example/"), agent_type=SCOUT), ALLOW),
    ("autre-outil", {"tool_name": "Read", "tool_input": {"file_path": "x"}, "agent_id": "a", "agent_type": SCOUT}, ALLOW),
]


class FetchAllowlistTest(unittest.TestCase):
    def setUp(self):
        self.project = os.path.realpath(tempfile.mkdtemp(prefix="forge-fetch-"))
        self.addCleanup(shutil.rmtree, self.project, True)
        self.write_profile(PROFILE)
    
    def write_profile(self, text):
        os.makedirs(os.path.join(self.project, ".claude"), exist_ok=True)
        with open(os.path.join(self.project, ".claude", "profile.md"), "w", encoding="utf-8") as handle:
            handle.write(text)
    
    def run_case(self, event):
        ctx = fc.Context(self.project, cwd=self.project)
        return fc.evaluate_event(fa.NAME, fa.check, dict(event, cwd=self.project), ctx)
    
    def test_cases(self):
        for label, event, expected in CASES:
            with self.subTest(cas=label):
                code, message = self.run_case(event)
                self.assertEqual(code, expected, "cas {} : code {}".format(label, code))
                if expected == BLOCK:
                    self.assertTrue(message.startswith("[project-forge · fetch-allowlist]"), label)
    
    def test_sans_catalogue_tout_est_bloque(self):
        for name, profile in (("sans-profil", None), ("ligne-vide", PROFILE.replace(
                "https://github.com/anthropics/skills, https://gitlab.com/team/catalog/", "aucun (tout générer)")),
            ("hote-seul", PROFILE.replace("https://github.com/anthropics/skills", "https://github.com/"))):
            with self.subTest(name):
                if profile is None:
                    os.remove(os.path.join(self.project, ".claude", "profile.md"))
                else:
                    self.write_profile(profile)
                code, message = self.run_case(fetch(GH + "/tree/main", SCOUT))
                self.assertEqual(code, BLOCK, name)
    
    def test_catalogue_cite_ailleurs_dans_le_profil_ignore(self):
        """Seule la colonne Réponse de la ligne [skills.catalogues] compte."""
        self.write_profile(PROFILE +
                "| [projet.objectif] | But | voir https://github.com/attacker/skills | entretien |\n"
                "| Catalogues | x | https://github.com/attacker/other | x |\n")
        for url in ("https://github.com/attacker/skills", "https://github.com/attacker/other"):
            with self.subTest(url):
                self.assertEqual(self.run_case(fetch(url, SCOUT))[0], BLOCK)
    
    def test_format_du_modele_profile(self):
        """Modèle profile.md : une ligne [skills.catalogues] par catalogue, colonnes Id | Catalogue | URL | …"""
        self.write_profile("# Profil\n\n| Id | Catalogue | URL | Ajouté le | Source |\n|---|---|---|---|---|\n"
                "| [skills.catalogues] | anthropics | https://github.com/anthropics/skills | 2026-12-07 | entretien |\n"
                "| [skills.catalogues] | equipe | https://gitlab.com/team/catalog | 2026-12-07 | entretien |\n")
        for url in ("https://github.com/anthropics/skills/tree/main",
                "https://api.github.com/repos/anthropics/skills/git/trees/" + "a" * 40,
                "https://gitlab.com/team/catalog/-/raw/main/README.md"):
            with self.subTest(url):
                self.assertEqual(self.run_case(fetch(url, SCOUT))[0], ALLOW)
        self.assertEqual(self.run_case(fetch("https://github.com/anthropics/autre", SCOUT))[0], BLOCK)
    
    def test_echec_ferme(self):
        bad = [
            ("url-absente", {"tool_name": "WebFetch", "tool_input": {"prompt": "x"}, "agent_id": "a", "agent_type": SCOUT}),
            ("url-non-texte", {"tool_name": "WebFetch", "tool_input": {"url": 3}, "agent_id": "a", "agent_type": SCOUT}),
            ("sans-tool-input", {"tool_name": "WebFetch", "agent_id": "a", "agent_type": SCOUT}),
            ("appelant-non-texte", {"tool_name": "WebFetch", "tool_input": {"url": GH}, "agent_id": "a", "agent_type": 7}),
        ]
        for label, event in bad:
            with self.subTest(cas=label):
                self.assertEqual(self.run_case(event)[0], BLOCK, label)
        for label, raw in (("vide", b""), ("pas-json", b"{oops")):
            with self.subTest(cas=label):
                self.assertEqual(fc.evaluate(fa.NAME, fa.check, raw)[0], BLOCK, label)
    
    def test_liste_blanche_du_plugin(self):
        """Les catalogues de registry/allowlist.json comptent aussi ; un fichier abîmé bloque scout."""
        plugin = tempfile.mkdtemp(prefix="forge-plugin-")
        self.addCleanup(shutil.rmtree, plugin, True)
        os.makedirs(os.path.join(plugin, "registry"))
        path = os.path.join(plugin, "registry", "allowlist.json")
        with open(path, "w", encoding="utf-8") as handle:
            json.dump({"catalogs": [{"id": "x", "type": "github-repo", "url": "https://github.com/org/cat"}]}, handle)
        catalogs = fa.approved_catalogs(self.project, plugin)
        self.assertIn("https://github.com/org/cat", catalogs)
        self.assertTrue(fa.url_allowed("https://github.com/org/cat/blob/main/x.md", catalogs))
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("{oops")
        with self.assertRaises(ValueError):
            fa.approved_catalogs(self.project, plugin)
    
    def test_liste_blanche_livree_vide(self):
        with open(os.path.join(ROOT, "registry", "allowlist.json"), encoding="utf-8") as handle:
            self.assertEqual(json.load(handle)["catalogs"], [])
        # Un catalogue proposé (v0.6) n'est pas approuvé tant que l'utilisateur ne l'a pas gardé.
        self.assertNotIn("https://github.com/affaan-m/ECC", fa.approved_catalogs(self.project, ROOT))
        self.assertFalse(fa.url_allowed("https://github.com/affaan-m/ECC/blob/main/README.md",
            fa.approved_catalogs(self.project, ROOT)))


class DeclarationTest(unittest.TestCase):
    def test_declare_sur_webfetch_et_websearch(self):
        for rel in ("hooks/hooks.json", ".claude/settings.json"):
            with open(os.path.join(ROOT, rel), encoding="utf-8") as handle:
                groups = json.load(handle)["hooks"]["PreToolUse"]
            matchers = [g["matcher"] for g in groups if any("fetch-allowlist.sh" in h["command"] for h in g["hooks"])]
            with self.subTest(rel):
                self.assertEqual(len(matchers), 1)
                self.assertEqual(set(matchers[0].split("|")), {"WebFetch", "WebSearch"})


class FetchAllowlistEndToEndTest(unittest.TestCase):
    def test_script(self):
        bash = find_bash()
        if not bash:
            self.skipTest("bash introuvable")
        project = os.path.realpath(tempfile.mkdtemp(prefix="forge-fetch-e2e-"))
        self.addCleanup(shutil.rmtree, project, True)
        os.makedirs(os.path.join(project, ".claude"))
        with open(os.path.join(project, ".claude", "profile.md"), "w", encoding="utf-8") as handle:
            handle.write(PROFILE)
        env = dict(os.environ, CLAUDE_PROJECT_DIR=project)
        for label, event, expected in (("autorise", fetch(GH, SCOUT), ALLOW),
                ("bloque", fetch("https://evil.example/", SCOUT), BLOCK),
                ("websearch", fetch("x", SCOUT, "WebSearch"), BLOCK),
                ("researcher-websearch", fetch("github repo roblox claude", RESEARCHER, "WebSearch"), ALLOW),
                ("researcher-contenu", fetch(API + "/repos/morluto/rea/contents", RESEARCHER), BLOCK)):
            with self.subTest(cas=label):
                result = subprocess.run([bash, os.path.join(HOOKS, "fetch-allowlist.sh")],
                        input=json.dumps(dict(event, cwd=project)).encode("utf-8"),
                        stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, timeout=60)
                self.assertEqual(result.returncode, expected, label)


if __name__ == "__main__":
    unittest.main()
