# -*- coding: utf-8 -*-
"""
Cohérence des composants du plugin (agents, skills, modèles de génération).

Ces fichiers sont des consignes pour Claude, pas du code : ces tests vérifient ce qui peut
l'être mécaniquement (en-têtes, statut par version, identifiants partagés, chemins cités,
permissions de base sûres). Leur comportement réel se vérifie en session de Claude Code.
"""
from __future__ import annotations

import json
import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "hooks", "lib"))

import model_router  # noqa: E402

# Composants actifs en v0.6, et composants encore à l'état de squelette.
ACTIVE = {"agents/advisor.md", "agents/analyst.md", "agents/explorer.md", "agents/reviewer.md", "agents/generator.md",
        "agents/scout.md", "agents/security.md", "agents/researcher.md",
        "skills/init/SKILL.md", "skills/interview/SKILL.md", "skills/generate/SKILL.md",
        "skills/research/SKILL.md", "skills/audit/SKILL.md"}
SKELETONS = set()
SKELETON_MARK = "Statut actuel : v0.1 (non disponible)"

ID_RE = re.compile(r"^\|\s*\[([a-z_]+\.[a-z_]+)\]\s*\|", re.M)
PLACEHOLDER_RE = re.compile(r"\{\{([a-z_.]+)\}\}")
PLUGIN_PATH_RE = re.compile(r"\$\{CLAUDE_PLUGIN_ROOT\}/([\w./-]+)")
# Valeurs calculées par `generate`, en plus des identifiants du profil.
CLAUDE_MD_EXTRAS = {"nom_du_projet", "forge_version", "sensible.fichiers_liste", "missions_proposees"}


def read(relative):
    with open(os.path.join(ROOT, relative), encoding="utf-8") as handle:
        return handle.read()


def components():
    found = ["agents/" + n for n in os.listdir(os.path.join(ROOT, "agents")) if n.endswith(".md")]
    for name in os.listdir(os.path.join(ROOT, "skills")):
        if os.path.isfile(os.path.join(ROOT, "skills", name, "SKILL.md")):
            found.append("skills/{}/SKILL.md".format(name))
    return sorted(found)


class ComponentTest(unittest.TestCase):
    def test_every_component_is_classified(self):
        self.assertEqual(set(components()), ACTIVE | SKELETONS)
    
    def test_frontmatter(self):
        for relative in components():
            with self.subTest(fichier=relative):
                meta = model_router.read_frontmatter(os.path.join(ROOT, relative))
                expected = os.path.basename(relative)[:-3] if relative.startswith("agents/") \
                        else relative.split("/")[1]
                self.assertEqual(meta.get("name"), expected)
                self.assertTrue(meta.get("description"), "description absente")
                if relative.startswith("agents/"):
                    self.assertTrue(meta.get("tools"), "tools absent (moindre privilège)")
                    self.assertNotEqual(meta.get("model", "").lower(), "inherit")
    
    def test_status_matches_version(self):
        for relative in sorted(ACTIVE):
            with self.subTest(actif=relative):
                text = read(relative)
                self.assertNotIn(SKELETON_MARK, text)
                self.assertNotIn("SQUELETTE", text)
        for relative in sorted(SKELETONS):
            with self.subTest(squelette=relative):
                self.assertIn(SKELETON_MARK, read(relative))
    
    def test_side_effect_skills_are_user_only(self):
        """init et audit écrivent des fichiers : seul l'utilisateur peut les lancer."""
        for relative in ("skills/init/SKILL.md", "skills/audit/SKILL.md"):
            with self.subTest(fichier=relative):
                meta = model_router.read_frontmatter(os.path.join(ROOT, relative))
                self.assertEqual(meta.get("disable-model-invocation"), "true")
    
    def test_skills_only_preapprove_reading(self):
        for relative in components():
            if relative.startswith("skills/"):
                with self.subTest(fichier=relative):
                    meta = model_router.read_frontmatter(os.path.join(ROOT, relative))
                    tools = {t.strip() for t in meta.get("allowed-tools", "").split(",") if t.strip()}
                    self.assertTrue(tools <= {"Read", "Grep", "Glob"}, sorted(tools))
    
    def test_plugin_paths_exist(self):
        for relative in components():
            for path in PLUGIN_PATH_RE.findall(read(relative)):
                with self.subTest(fichier=relative, chemin=path):
                    self.assertTrue(os.path.exists(os.path.join(ROOT, path.rstrip("."))), path)


class InterviewProfileTest(unittest.TestCase):
    def test_same_identifiers(self):
        questions = ID_RE.findall(read("skills/interview/questions.md"))
        profile = ID_RE.findall(read("skills/generate/templates/profile.md"))
        self.assertEqual(len(questions), len(set(questions)), "identifiant en double")
        self.assertEqual(set(questions), set(profile))
    
    def test_claude_md_placeholders_are_known(self):
        profile = set(ID_RE.findall(read("skills/generate/templates/profile.md")))
        used = set(PLACEHOLDER_RE.findall(read("skills/generate/templates/CLAUDE.md")))
        self.assertTrue(used, "aucun placeholder trouvé")
        self.assertEqual(sorted(used - profile - CLAUDE_MD_EXTRAS), [])
    
    def test_generate_templates_exist(self):
        text = read("skills/generate/SKILL.md")
        for name in re.findall(r"templates/([\w.]+\.(?:md|json))", text):
            with self.subTest(modele=name):
                self.assertTrue(os.path.isfile(os.path.join(ROOT, "skills/generate/templates", name)))


class GeneratedTemplatesTest(unittest.TestCase):
    """Les modèles de règle, skill et agent imposent la justification et les bons en-têtes."""
    
    def test_justification_line(self):
        for name in ("rule.md", "skill.md", "role-skill.md", "agent.md"):
            with self.subTest(modele=name):
                self.assertIn("<!-- project-forge: source = {{source}} -->",
                        read("skills/generate/templates/" + name))
    
    def test_agent_template_fields(self):
        text = read("skills/generate/templates/agent.md")
        for field in ("name: {{nom}}", "tools: {{outils}}", "model: {{modele}}"):
            self.assertIn(field, text)
    
    def test_skill_template_is_safe(self):
        text = read("skills/generate/templates/skill.md")
        self.assertIn("allowed-tools: Read, Grep, Glob\n", text)
        self.assertIn("disable-model-invocation: true", text)
    
    def test_role_skill_template_can_be_preloaded(self):
        """Un skill de rôle préchargé (skills: d'un agent) ne doit jamais porter disable-model-invocation."""
        text = read("skills/generate/templates/role-skill.md")
        head = text.split("-->", 1)[1]
        self.assertIn("allowed-tools: Read, Grep, Glob\n", head)
        self.assertNotIn("disable-model-invocation", head)
        self.assertIn("skills:\n{{skills_liste}}\n", read("skills/generate/templates/agent.md"))
    
    def test_generator_cannot_touch_hooks(self):
        """generator n'a pas Bash : hooks et empreintes passent par forge_tool.py."""
        meta = model_router.read_frontmatter(os.path.join(ROOT, "agents/generator.md"))
        self.assertNotIn("Bash", meta.get("tools", ""))
        self.assertIn("Bash", meta.get("disallowedTools", ""))
        self.assertIn("forge_tool.py install-hooks", read("skills/generate/SKILL.md"))


class BaseSettingsTest(unittest.TestCase):
    """Le socle de permissions que `generate` écrit dans chaque projet."""
    
    @classmethod
    def setUpClass(cls):
        cls.perms = json.loads(read("skills/generate/templates/settings.base.json"))["permissions"]
    
    def test_irreversible_actions_denied(self):
        for rule in ("Bash(sudo *)", "Bash(git push --force*)", "Bash(git push -f*)",
                "Bash(git reset --hard*)", "Bash(git clean *)", "Read(.env)", "Read(**/*.pem)"):
            with self.subTest(regle=rule):
                self.assertIn(rule, self.perms["deny"])
    
    def test_sensitive_actions_not_allowed(self):
        sensitive = ("git push", "WebFetch", "WebSearch", "curl", "wget", "install", "rm -rf", "Edit",
                "Write", "git commit")
        for rule in self.perms["allow"]:
            with self.subTest(regle=rule):
                self.assertFalse(any(word in rule for word in sensitive), rule)
    
    def test_no_rule_in_two_lists(self):
        lists = [set(self.perms[k]) for k in ("allow", "ask", "deny")]
        self.assertFalse(lists[0] & lists[1] or lists[0] & lists[2] or lists[1] & lists[2])
    
    def test_same_deny_as_plugin_dev_settings(self):
        """Le socle n'est pas plus faible que les réglages du dépôt du plugin lui-même."""
        dev = json.loads(read(".claude/settings.json"))["permissions"]["deny"]
        kept = [r for r in dev if "origin main" not in r and "HEAD:main" not in r]
        self.assertEqual(sorted(set(kept) - set(self.perms["deny"])), [])


if __name__ == "__main__":
    unittest.main()
