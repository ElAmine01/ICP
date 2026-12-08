# -*- coding: utf-8 -*-
"""
Tests de scripts/forge_tool.py : installation des hooks dans un projet, inventaire
forge.lock.json et contrôle mécanique d'une configuration générée.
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
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import forge_tool as ft  # noqa: E402
import forge_quarantine as fq  # noqa: E402
from test_hooks import find_bash  # noqa: E402

PROFILE = ("# Profil du projet\n\n| Id | Question | Réponse | Source |\n|---|---|---|---|\n"
        "| [projet.type] | Type | web back / API | analyse : package.json |\n")
RULE = ("<!-- project-forge: source = analyse : .github/workflows/ci.yml -->\n"
        "# Tests\n\nLancer `npm test` avant de terminer une tâche.\n")
AGENT = ("---\nname: test-runner\ndescription: Lance les tests et résume les échecs.\n"
            "tools: Read, Grep, Glob, Bash(npm test *)\nmodel: haiku\n---\n"
            "<!-- project-forge: source = entretien : [commandes.test] -->\nTu lances `npm test`.\n")
SKILL = ("---\nname: add-route\ndescription: Ajoute une route Express avec son test.\n"
            "allowed-tools: Read, Grep, Glob\n---\n"
            "<!-- project-forge: source = analyse : src/server.js -->\n# Ajouter une route\n")


class ProjectCase(unittest.TestCase):
    """Un projet minimal, configuré comme le ferait /project-forge:init en v0.3."""
    
    def setUp(self):
        self.project = os.path.realpath(tempfile.mkdtemp(prefix="forge-tool-"))
        self.addCleanup(shutil.rmtree, self.project, True)
        base = ft.read_json(os.path.join(ROOT, "skills/generate/templates/settings.base.json"))
        self.write(".claude/settings.json", json.dumps(base, indent=2))
        self.write("CLAUDE.md", "# demo\n\nLancer `npm test`.\n")
        self.write(".claude/profile.md", PROFILE)
        self.write(".claude/lessons.md", "# Leçons du projet\n")
        self.write(".claude/rules/tests.md", RULE)
        self.write(".claude/agents/test-runner.md", AGENT)
        self.write(".claude/skills/add-route/SKILL.md", SKILL)
    
    def write(self, rel, text):
        ft.write_text(os.path.join(self.project, rel), text)
    
    def path(self, rel):
        return os.path.join(self.project, rel)
    
    def settings(self):
        return ft.read_json(self.path(".claude/settings.json"))
    
    def configure(self):
        """Configuration complète et conforme : hooks installés, inventaire à jour."""
        ft.install_hooks(self.project, ROOT)
        ft.write_json(self.path(".claude/forge.lock.json"), ft.build_lock(self.project, ROOT))
    
    def problems(self):
        return ft.check_config(self.project, ROOT)
    
    def assertProblem(self, fragment):
        problems = self.problems()
        self.assertTrue(any(fragment in p for p in problems),
            "« {} » attendu parmi : {}".format(fragment, problems))


class InstallHooksTest(ProjectCase):
    def test_copies_exact_files(self):
        ft.install_hooks(self.project, ROOT)
        for rel in ft.HOOK_FILES:
            with self.subTest(fichier=rel):
                self.assertTrue(ft.same_content(self.path(".claude/" + rel), os.path.join(ROOT, rel)))
        self.assertTrue(os.path.isfile(self.path(".claude/hooks/.gitattributes")))
    
    def test_model_router_not_copied(self):
        ft.install_hooks(self.project, ROOT)
        self.assertFalse(os.path.exists(self.path(".claude/hooks/model-router.sh")))
        self.assertNotIn("model-router", " ".join(ft.declared_commands(self.settings())))
    
    def test_declares_three_hooks_with_plugin_matchers(self):
        ft.install_hooks(self.project, ROOT)
        groups = self.settings()["hooks"]["PreToolUse"]
        self.assertEqual(len(groups), 3)
        plugin = {g["matcher"] for g in ft.read_json(os.path.join(ROOT, "hooks/hooks.json"))["hooks"]["PreToolUse"]}
        for group in groups:
            with self.subTest(matcher=group["matcher"]):
                self.assertIn(group["matcher"], plugin)
                self.assertTrue(group["hooks"][0]["command"].startswith('bash "$CLAUDE_PROJECT_DIR/.claude/hooks/'))
    
    def test_idempotent_and_keeps_user_settings(self):
        settings = self.settings()
        settings["model"] = "sonnet"
        settings["hooks"] = {"PreToolUse": [{"matcher": "Bash", "hooks": [
            {"type": "command", "command": "echo hook-utilisateur"}]}]}
        ft.write_json(self.path(".claude/settings.json"), settings)
        ft.install_hooks(self.project, ROOT)
        report = ft.install_hooks(self.project, ROOT)
        after = self.settings()
        self.assertEqual(after["model"], "sonnet")
        self.assertEqual(len(after["hooks"]["PreToolUse"]), 4)
        self.assertIn("echo hook-utilisateur", ft.declared_commands(after))
        self.assertEqual(sum(line.startswith("déjà déclaré") for line in report), 3)
    
    def test_restores_modified_hook(self):
        ft.install_hooks(self.project, ROOT)
        self.write(".claude/hooks/block-destructive.sh", "exit 0\n")
        report = ft.install_hooks(self.project, ROOT)
        self.assertIn("mis à jour : .claude/hooks/block-destructive.sh", report)
        self.assertTrue(ft.same_content(self.path(".claude/hooks/block-destructive.sh"),
                os.path.join(ROOT, "hooks/block-destructive.sh")))
    
    def test_invalid_settings_is_an_error(self):
        self.write(".claude/settings.json", "{oops")
        with self.assertRaises(ft.ForgeError):
            ft.install_hooks(self.project, ROOT)


class InstalledHooksWorkTest(ProjectCase):
    """Les hooks copiés bloquent réellement, sans le plugin, lancés comme par Claude Code."""
    
    def test_copied_hooks_block(self):
        bash = find_bash()
        if not bash:
            self.skipTest("bash introuvable")
        ft.install_hooks(self.project, ROOT)
        cases = [
            ("block-destructive", "Bash", {"command": "rm -rf ~"}, 2),
            ("block-destructive", "Bash", {"command": "ls -la"}, 0),
            ("protect-secrets", "Read", {"file_path": ".env"}, 2),
            # Le projet de test est dans le dossier temporaire, où l'écriture est permise : on vise le
            # dossier personnel (le hook ne fait qu'évaluer, rien n'est écrit).
            ("confine-to-project", "Write", {"file_path": os.path.expanduser("~/forge-test.txt"), "content": "x"}, 2),
            ("confine-to-project", "Write", {"file_path": ".claude/hooks/protect-secrets.sh", "content": "exit 0"}, 2),
            ("confine-to-project", "Write", {"file_path": "src/app.js", "content": "x"}, 0),
        ]
        env = dict(os.environ, CLAUDE_PROJECT_DIR=self.project)
        env.pop("CLAUDE_PLUGIN_ROOT", None)
        for hook, tool, data, expected in cases:
            with self.subTest(hook=hook, outil=tool, attendu=expected):
                event = {"hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": data,
                        "cwd": self.project, "session_id": "test"}
                result = subprocess.run([bash, self.path(".claude/hooks/{}.sh".format(hook))],
                        input=json.dumps(event).encode("utf-8"), stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE, env=env, timeout=60)
                self.assertEqual(result.returncode, expected)


class LockTest(ProjectCase):
    def test_inventory(self):
        ft.install_hooks(self.project, ROOT)
        lock = ft.build_lock(self.project, ROOT, today="2026-12-03")
        kinds = {}
        for entry in lock["entries"]:
            kinds.setdefault(entry["kind"], []).append(entry["path"])
            self.assertEqual(entry["sha256"], ft.sha256_file(self.path(entry["path"])))
        self.assertEqual(sorted(kinds), ["agent", "claude-md", "hook", "lessons", "profile", "rule",
                "settings", "skill"])
        self.assertEqual(len(kinds["hook"]), len(ft.HOOK_FILES))
        self.assertEqual(lock["projectType"], "web back / API")
        self.assertEqual(lock["generator"]["version"], ft.plugin_version(ROOT))
        rule = next(e for e in lock["entries"] if e["kind"] == "rule")
        self.assertEqual(rule["justification"], {"type": "analyse", "ref": "analyse : .github/workflows/ci.yml"})
    
    def test_crlf_checkout_is_not_a_change(self):
        """Un clone Windows (core.autocrlf=true) passe les fichiers texte en CRLF : pas une modification."""
        self.configure()
        for rel in ("CLAUDE.md", ".claude/rules/tests.md", ".claude/settings.json"):
            with open(self.path(rel), "rb") as handle:
                data = handle.read()
            with open(self.path(rel), "wb") as handle:
                handle.write(data.replace(b"\n", b"\r\n"))
        self.assertEqual(self.problems(), [])
    
    def test_real_change_still_detected(self):
        self.configure()
        with open(self.path("CLAUDE.md"), "ab") as handle:
            handle.write(b"\r\nAjout.\r\n")
        self.assertProblem("empreinte différente")
    
    def test_keeps_install_date_of_unchanged_files(self):
        ft.write_json(self.path(".claude/forge.lock.json"), ft.build_lock(self.project, ROOT, "2026-01-01"))
        self.write(".claude/rules/tests.md", RULE + "Ajout.\n")
        lock = ft.build_lock(self.project, ROOT, "2026-12-03")
        dates = {e["path"]: e["installedAt"] for e in lock["entries"]}
        self.assertEqual(dates["CLAUDE.md"], "2026-01-01")
        self.assertEqual(dates[".claude/rules/tests.md"], "2026-12-03")
    
    def test_keeps_external_entries(self):
        external = {"path": ".claude/skills/ext/SKILL.md", "kind": "skill", "origin": "adapted",
            "sha256": "0" * 64}
        ft.write_json(self.path(".claude/forge.lock.json"), {"entries": [external], "catalogs": [{"id": "c"}]})
        lock = ft.build_lock(self.project, ROOT)
        self.assertIn(external, lock["entries"])
        self.assertEqual(lock["catalogs"], [{"id": "c"}])


class CheckTest(ProjectCase):
    def test_conforming_configuration(self):
        self.configure()
        self.assertEqual(self.problems(), [])
    
    def test_plugin_hooks_only_is_conforming(self):
        """Sans hooks copiés (ceux du plugin s'appliquent), la configuration reste conforme."""
        ft.write_json(self.path(".claude/forge.lock.json"), ft.build_lock(self.project, ROOT))
        self.assertEqual(self.problems(), [])
    
    def test_detects(self):
        cases = [
            ("hook modifié", lambda: self.write(".claude/hooks/lib/launcher.sh", "return 0\n"),
                "hook modifié"),
            ("hook supprimé", lambda: os.remove(self.path(".claude/hooks/protect-secrets.sh")),
                "hook manquant"),
            ("deny retiré", lambda: self.edit_perms("deny", remove="Bash(sudo *)"), "règle deny du socle"),
            ("push autorisé", lambda: self.edit_perms("allow", add="Bash(git push *)"), "action sensible"),
            ("leçons sans accord", lambda: self.edit_perms("ask", remove="Bash(*forge_lessons.py* add*)"),
                "mémoire protégée absente"),
            ("leçons autorisées", lambda: self.edit_perms("allow", add="Bash(python3 *forge_lessons.py*)"),
                "action sensible"),
            ("bypass", lambda: self.edit_perms("defaultMode", value="bypassPermissions"), "bypassPermissions"),
            ("plugin désactivé", lambda: self.edit_settings("enabledPlugins", {"project-forge@local": False}),
                "désactivé"),
            ("agent sur inherit", lambda: self.write(".claude/agents/test-runner.md",
                AGENT.replace("model: haiku", "model: inherit")), "jamais inherit"),
            ("agent sans tools", lambda: self.write(".claude/agents/test-runner.md",
                AGENT.replace("tools: Read, Grep, Glob, Bash(npm test *)\n", "")), "tools absent"),
            ("agent avec Agent", lambda: self.write(".claude/agents/test-runner.md",
                AGENT.replace("tools: Read,", "tools: Agent, Read,")), "outil Agent"),
            ("agent web + Bash", lambda: self.write(".claude/agents/test-runner.md",
                AGENT.replace("tools: Read,", "tools: WebFetch, Read,")), "contenu externe"),
            ("skill Bash total", lambda: self.write(".claude/skills/add-route/SKILL.md",
                SKILL.replace("allowed-tools: Read, Grep, Glob", "allowed-tools: Read, Bash")), "tout Bash"),
            ("règle sans source", lambda: self.write(".claude/rules/style.md", "# Style\n"), "justification absente"),
            ("placeholder", lambda: self.write("CLAUDE.md", "# {{nom_du_projet}}\n"), "placeholder"),
            ("secret", lambda: self.write(".claude/rules/tests.md",
                RULE + "postgres://admin:hunter2@db/prod\n"), "secret"),
            ("fichier modifié", lambda: self.write("CLAUDE.md", "# demo modifié\n"), "empreinte différente"),
        ]
        for label, change, fragment in cases:
            with self.subTest(cas=label):
                self.setUp()
                self.configure()
                change()
                self.assertProblem(fragment)
    
    def test_missing_lock(self):
        ft.install_hooks(self.project, ROOT)
        self.assertProblem("forge.lock.json absent")
    
    def test_unlisted_file(self):
        self.configure()
        self.write(".claude/rules/nouvelle.md", RULE)
        self.assertProblem("non inventorié")
    
    def edit_perms(self, key, add=None, remove=None, value=None):
        settings = self.settings()
        perms = settings["permissions"]
        if value is not None:
            perms[key] = value
        if add:
            perms[key].append(add)
        if remove:
            perms[key].remove(remove)
        ft.write_json(self.path(".claude/settings.json"), settings)
    
    def edit_settings(self, key, value):
        settings = self.settings()
        settings[key] = value
        ft.write_json(self.path(".claude/settings.json"), settings)


class CommandLineTest(ProjectCase):
    def run_tool(self, *args):
        return subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "forge_tool.py")] + list(args),
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
    
    def test_exit_codes(self):
        self.assertEqual(self.run_tool("install-hooks", "--project", self.project).returncode, 0)
        self.assertEqual(self.run_tool("check", "--project", self.project).returncode, 1)  # pas de lock
        self.assertEqual(self.run_tool("lock", "--project", self.project).returncode, 0)
        result = self.run_tool("check", "--project", self.project)
        self.assertEqual(result.returncode, 0, result.stdout.decode("utf-8", "replace"))
        self.assertEqual(self.run_tool("check", "--project", self.path("absent")).returncode, 2)


CATALOG = "https://github.com/anthropics/skills"
ADAPTED = ("---\nname: pdf-tools\ndescription: Extraire le texte des PDF du dossier docs/.\n"
            "allowed-tools: Read, Grep, Glob\n---\n"
            "<!-- project-forge: source = adapté de https://github.com/anthropics/skills (skills/pdf) -->\n"
            "# Outils PDF\n")


class AdoptTest(ProjectCase):
    """Inscription d'un skill externe adapté (v0.4) et contrôle de son entrée."""
    
    IDENT = "anthropics/pdf"
    
    def setUp(self):
        super().setUp()
        self.write(".claude/profile.md", PROFILE + "| [skills.catalogues] | anthropics | {} | 2026-12-07 | "
                "entretien |\n".format(CATALOG))
        self.configure()
        self.write(".claude/skills/pdf-tools/SKILL.md", ADAPTED)
        self.quarantine()
    
    def quarantine(self, verdict="OK", spector=None, spector_llm=None, repository=CATALOG, kind=None):
        fq.clean(self.project, self.IDENT)
        source = {"repository": repository, "commit": "a" * 40, "path": "skills/pdf"}
        files = {"SKILL.md": (b"---\nname: pdf\n---\n# PDF\n", False)}
        if kind is not None:  # pièce d'un seul fichier (v0.6)
            source.update(kind=kind, path="pieces/pdf.md")
            files = {"pdf.md": (b"# PDF\n", False)}
        manifest = fq.store(self.project, self.IDENT, source, files)
        spector = spector or {"status": "lu", "version": "2.13.9", "recommendation": "CAUTION", "score": 7,
                "issues": 1}
        spector_llm = spector_llm or {"status": "lu", "version": "2.13.9", "recommendation": "SAFE", "score": 3,
                "issues": 0}
        fq.write_json(os.path.join(fq.quarantine_dir(self.project, self.IDENT), "scan.json"),
            {"verdict": verdict, "sha256": manifest["sha256"], "kind": manifest.get("kind", "skill"),
                "skillspector": spector,
                "skillspector_llm": spector_llm, "findings": []})
        return manifest
    
    def adopt(self, **changes):
        args = dict(ident=self.IDENT, skill="pdf-tools", security="SUSPECT", reviewer="APPROUVÉ")
        args.update(changes)
        return ft.adopt(self.project, ROOT, today="2026-12-07", **args)
    
    def lock(self):
        return ft.read_json(self.path(".claude/forge.lock.json"))
    
    def test_inscription_puis_check_conforme(self):
        manifest = self.quarantine()
        entry = self.adopt()
        self.assertEqual(entry["origin"], "adapted")
        self.assertEqual(entry["upstreamSha256"], manifest["sha256"])
        self.assertEqual(entry["source"], {"catalog": "anthropics", "repository": CATALOG, "commit": "a" * 40,
            "path": "skills/pdf", "kind": "skill"})
        self.assertEqual(entry["checks"], {"scanner": "OK", "security": "SUSPECT", "reviewer": "APPROUVÉ",
            "skillspector": {"version": "2.13.9", "recommendation": "CAUTION", "score": 7},
            "skillspectorLlm": {"version": "2.13.9", "recommendation": "SAFE", "score": 3}})
        self.assertIn(entry, self.lock()["entries"])
        self.assertEqual([c["url"] for c in self.lock()["catalogs"]], [CATALOG])
        self.assertEqual(self.problems(), [])
        # Un « lock » relancé garde l'entrée adaptée telle quelle.
        ft.write_json(self.path(".claude/forge.lock.json"), ft.build_lock(self.project, ROOT))
        self.assertIn(entry, self.lock()["entries"])
        self.assertEqual(self.problems(), [])
    
    def test_refus(self):
        absent = {"status": "absent", "version": None, "recommendation": None, "score": None, "issues": 0}
        cases = (
            ("security-bloque", {"security": "BLOQUÉ"}, {}),
            ("reviewer-non-approuve", {"reviewer": "À CORRIGER"}, {}),
            ("identifiant", {"ident": "../x"}, {}),
            ("nom-de-skill", {"skill": "../pdf"}, {}),
            ("version-adaptee-absente", {"skill": "absent"}, {}),
            ("scan-bloque", {}, {"verdict": "BLOQUÉ"}),
            ("skillspector-absent", {}, {"spector": absent}),
            ("passe-llm-non-lancee", {}, {"spector_llm": dict(absent, status="non lancée : verdict déjà BLOQUÉ")}),
            ("passe-llm-bloquante", {}, {"spector_llm": dict(absent, status="lu", recommendation="DO_NOT_INSTALL")}),
            ("catalogue-non-approuve", {}, {"repository": "https://github.com/autre/skills"}),
            ("quarantaine-modifiee", {}, None),
        )
        before = self.lock()
        for name, adopt_changes, quarantine_changes in cases:
            with self.subTest(name):
                self.quarantine(**(quarantine_changes or {}))
                if quarantine_changes is None:
                    with open(os.path.join(fq.quarantine_dir(self.project, self.IDENT), "files", "ajout.md"), "w") as h:
                        h.write("ajouté après le scan")
                with self.assertRaises((ft.ForgeError, fq.ForgeError)):
                    self.adopt(**adopt_changes)
                self.assertEqual(self.lock(), before)
    
    def test_agent_regle_et_methode(self):
        """v0.6 : chaque type de pièce va à sa place et garde son type d'origine."""
        source = "<!-- project-forge: source = adapté de https://github.com/anthropics/skills (pieces/pdf.md) -->\n"
        cases = (
            ("agent", "relecteur-pdf", ".claude/agents/relecteur-pdf.md", "agent",
                "---\nname: relecteur-pdf\ndescription: Relit les PDF générés.\ntools: Read, Grep, Glob\n"
                "model: sonnet\n---\n" + source + "Tu relis les PDF.\n"),
            ("rule", "pdf", ".claude/rules/pdf.md", "rule", source + "# PDF\n\nNe jamais versionner les PDF générés.\n"),
            ("methode", "chaine-pdf", ".claude/skills/chaine-pdf/SKILL.md", "skill",
                ADAPTED.replace("name: pdf-tools", "name: chaine-pdf")),
        )
        self.adopt()  # le skill pdf-tools écrit par setUp
        for kind, name, rel, lock_kind, text in cases:
            with self.subTest(kind):
                self.quarantine(kind=kind)
                self.write(rel, text)
                entry = self.adopt(kind=kind, skill=name)
                self.assertEqual((entry["path"], entry["kind"], entry["source"]["kind"]), (rel, lock_kind, kind))
                self.assertIn(entry, self.lock()["entries"])
                self.assertEqual(self.problems(), [])

    def test_refus_selon_le_type(self):
        self.write(".claude/agents/scout.md", AGENT)
        self.write(".claude/agents/relecteur-pdf.md", AGENT)
        before = self.lock()
        cases = (
            ("agent-adopte-comme-skill", "agent", {}),
            ("skill-adopte-comme-agent", None, {"kind": "agent", "skill": "relecteur-pdf"}),
            ("regle-adoptee-comme-agent", "rule", {"kind": "agent", "skill": "relecteur-pdf"}),
            ("nom-reserve", "agent", {"kind": "agent", "skill": "scout"}),
            ("type-inconnu", "agent", {"kind": "mcp-server"}),
            ("regle-absente", "rule", {"kind": "rule", "skill": "absente"}),
        )
        for label, kind, changes in cases:
            with self.subTest(label):
                self.quarantine(kind=kind)
                with self.assertRaises((ft.ForgeError, fq.ForgeError)):
                    self.adopt(**changes)
                self.assertEqual(self.lock(), before)

    def test_check_detecte_un_type_incoherent(self):
        self.adopt()
        lock = self.lock()
        for kind in ("agent", "mcp-server"):
            with self.subTest(kind):
                entry = [e for e in lock["entries"] if e.get("origin") == "adapted"][0]
                entry["source"]["kind"] = kind
                ft.write_json(self.path(".claude/forge.lock.json"), lock)
                self.assertProblem("type de pièce d'origine")

    def test_check_detecte_une_entree_adaptee_alteree(self):
        self.adopt()
        cases = (
            ("verdict security", lambda e: e["checks"].update(security="BLOQUÉ")),
            ("commit figé", lambda e: e["source"].update(commit="main")),
            ("catalogues de forge.lock.json", lambda e: e["source"].update(repository="https://github.com/x/y")),
            ("recommandation SkillSpector", lambda e: e["checks"]["skillspector"].update(recommendation="DO_NOT_INSTALL")),
            ("passe LLM de SkillSpector", lambda e: e["checks"].pop("skillspectorLlm")),
            ("accord de l'utilisateur", lambda e: e.pop("approvedByUser")),
        )
        original = self.lock()
        for fragment, alter in cases:
            with self.subTest(fragment):
                lock = json.loads(json.dumps(original))
                alter([e for e in lock["entries"] if e.get("origin") == "adapted"][0])
                ft.write_json(self.path(".claude/forge.lock.json"), lock)
                self.assertProblem(fragment)
    
    def test_ligne_de_commande(self):
        tool = os.path.join(ROOT, "scripts", "forge_tool.py")
        base = [sys.executable, tool, "adopt", "--project", self.project, "--id", self.IDENT, "--skill", "pdf-tools",
            "--reviewer", "APPROUVÉ", "--security"]
        env = dict(os.environ, PYTHONIOENCODING="utf-8")
        refused = subprocess.run(base + ["BLOQUÉ"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, timeout=60)
        self.assertEqual(refused.returncode, 1, refused.stderr.decode("utf-8", "replace"))
        done = subprocess.run(base + ["RIEN DE SUSPECT DÉTECTÉ"], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                env=env, timeout=60)
        self.assertEqual(done.returncode, 0, done.stderr.decode("utf-8", "replace"))
        self.assertIn("inscrit : .claude/skills/pdf-tools/SKILL.md", done.stdout.decode("utf-8"))


ROLE_SKILL = ("---\nname: {}\ndescription: Conventions du projet pour les rôles de l'équipe.\n"
            "allowed-tools: Read, Grep, Glob\n---\n"
            "<!-- project-forge: source = profil d'équipe : application -->\n# Conventions\n")


class PreloadTest(ProjectCase):
    """skills: d'un agent généré : un skill absent ou désactivé serait ignoré SANS ERREUR."""
    
    def team_agent(self, skills_block):
        return AGENT.replace("model: haiku\n", "model: haiku\n" + skills_block)
    
    def test_preloaded_skills_parsing(self):
        cases = [
            ("liste-yaml", "skills:\n  - a-b\n  - 'c-d'\n", ["a-b", "c-d"]),
            ("liste-virgules", "skills: a-b, c-d\n", ["a-b", "c-d"]),
            ("liste-crochets", "skills: [a-b, \"c-d\"]\n", ["a-b", "c-d"]),
            ("absent", "", []),
        ]
        for label, block, expected in cases:
            with self.subTest(cas=label):
                self.assertEqual(ft.preloaded_skills(self.team_agent(block)), expected)
    
    def test_conforming_preload(self):
        self.write(".claude/skills/conventions-projet/SKILL.md", ROLE_SKILL.format("conventions-projet"))
        self.write(".claude/agents/test-runner.md", self.team_agent("skills:\n  - conventions-projet\n"))
        self.configure()
        self.assertEqual(self.problems(), [])
    
    def test_detects(self):
        many = "skills:\n" + "".join("  - s{:02d}\n".format(i) for i in range(33))
        cases = [
            ("absent", "skills:\n  - metier-testeur\n", "skill préchargé introuvable"),
            ("absent-virgules", "skills: conventions-projet, metier-testeur\n", "skill préchargé introuvable"),
            ("plugin", "skills:\n  - other-plugin:review\n", "nom invalide"),
            ("remontee", "skills:\n  - ../../outside\n", "nom invalide"),
            ("double", "skills:\n  - conventions-projet\n  - conventions-projet\n", "en double"),
            ("desactive", "skills:\n  - add-route\n", None),
            ("trop", many, "Claude Code n'injecte que"),
        ]
        for label, block, fragment in cases:
            with self.subTest(cas=label):
                self.setUp()
                self.write(".claude/skills/conventions-projet/SKILL.md", ROLE_SKILL.format("conventions-projet"))
                if label == "desactive":
                    self.write(".claude/skills/add-route/SKILL.md", SKILL.replace(
                        "allowed-tools: Read, Grep, Glob\n", "allowed-tools: Read, Grep, Glob\n"
                        "disable-model-invocation: true\n"))
                    fragment = "disable-model-invocation"
                self.write(".claude/agents/test-runner.md", self.team_agent(block))
                self.configure()
                self.assertProblem(fragment)


class TeamTest(unittest.TestCase):
    """Profils d'équipe livrés (skills/generate/teams/) et leur format (VISION.md, section 7)."""
    
    def test_shipped_profiles_are_valid(self):
        idents = ft.list_teams(ROOT)
        self.assertEqual(idents, ["application", "retro-ingenierie", "roblox", "video-blender"])
        for ident in idents:
            with self.subTest(profil=ident):
                self.assertEqual(ft.team_problems(ft.read_json(os.path.join(ft.teams_dir(ROOT),
                    ident + ".json")), ident), [])
    
    def test_types_match_interview(self):
        """Chaque type de projet de l'entretien (sauf « autre ») a un profil de départ."""
        with open(os.path.join(ROOT, "skills/interview/questions.md"), encoding="utf-8") as handle:
            line = next(l for l in handle if l.startswith("| [projet.type]"))
        offered = [t.strip() for t in line.split("|")[4].split("·")]
        covered = set()
        for ident in ft.list_teams(ROOT):
            covered |= set(ft.load_team(ROOT, ident)["types"])
        self.assertEqual(sorted(t for t in offered if not t.startswith("autre")), sorted(covered))
    
    def test_full_team(self):
        """L'équipe est complète dès le départ : tous les rôles du profil, quelle que soit la taille."""
        team = ft.full_team(ft.load_team(ROOT, "retro-ingenierie"))
        names = [r["nom"] for r in team["roles"]]
        self.assertEqual(names, ["analyste-binaire", "explorateur", "redacteur", "developpeur-outils", "verificateur"])
        self.assertNotIn("taille", team)
        analyst = team["roles"][0]
        self.assertEqual((analyst["modele"], analyst["outils"]), ("opus", ["Read", "Grep", "Glob"]))
        self.assertEqual(analyst["skills"], ["conventions-projet", "metier-analyste-binaire", "outils-desassembleur"])
        shared = {s["nom"]: s["roles"] for s in team["skills"]}
        self.assertEqual(shared["conventions-projet"], names)
        application = ft.full_team(ft.load_team(ROOT, "application"))
        self.assertEqual([r["nom"] for r in application["roles"]],
            ["architecte", "explorateur", "developpeur", "testeur", "relecteur", "securite"])
        self.assertEqual({s["nom"]: s["roles"] for s in application["skills"]}["outils-langage"],
            ["developpeur", "testeur"])
        for ident in ft.list_teams(ROOT):
            with self.subTest(profil=ident):
                data = ft.load_team(ROOT, ident)
                self.assertEqual(len(ft.full_team(data)["roles"]), len(data["roles"]))
    
    def test_unknown_profile(self):
        for ident in ("inconnu", "../agents/scout", "", None):
            with self.subTest(profil=ident):
                with self.assertRaises(ft.ForgeError):
                    ft.load_team(ROOT, ident)
    
    def test_refused_profiles(self):
        base = ft.load_team(ROOT, "retro-ingenierie")
        def changed(index, **values):
            data = json.loads(json.dumps(base))
            data["roles"][index].update(values)
            return data
        def without_producers():
            data = changed(2, outils=["Read", "Grep", "Glob"])
            data["roles"][3]["outils"] = ["Read", "Grep", "Glob"]
            return data
        cases = [
            ("modele-inherit", changed(1, modele="inherit")),
            ("outil-agent", changed(1, outils=["Read", "Agent"])),
            ("outil-reseau", changed(1, outils=["Read", "WebFetch"])),
            ("bash-libre", changed(1, outils=["Read", "Bash"])),
            ("sans-read", changed(1, outils=["Grep"])),
            ("hostile-sonnet", changed(0, modele="sonnet")),
            ("hostile-ecrit", changed(0, outils=["Read", "Write"])),
            ("hostile-commande", changed(0, outils=["Read", "Bash:commandes"])),
            ("verificateur-ecrit", changed(4, outils=["Read", "Edit"])),
            ("nom-reserve", changed(1, nom="scout")),
            ("nom-chef", changed(1, nom="chef-de-projet")),
            ("nom-invalide", changed(1, nom="../x")),
            ("nom-double", changed(1, nom="redacteur")),
            ("cle-tailles", changed(1, tailles=["grand"])),
            ("mcp-installe", changed(0, mcp={"outil": "Ghidra", "version": "v0.6"})),
            ("skill-outil-incoherent", changed(3, skills={"metier": None, "outils": {"id": "desassembleur", "besoin": "autre"}})),
            ("cle-en-trop", changed(1, permission="bypassPermissions")),
            ("sans-verification", changed(4, verifie=False)),
            ("sans-production", without_producers()),
            ("id-different", dict(base, id="autre")),
            ("sans-fini", dict(base, fini="")),
            ("sans-roles", dict(base, roles=[])),
        ]
        for label, data in cases:
            with self.subTest(cas=label):
                self.assertTrue(ft.team_problems(data, "retro-ingenierie"), label)
    
    def test_command_line(self):
        env = dict(os.environ, PYTHONIOENCODING="utf-8")
        script = os.path.join(ROOT, "scripts", "forge_tool.py")
        done = subprocess.run([sys.executable, script, "team", "--project", ROOT, "--profile", "roblox"],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
        self.assertEqual(done.returncode, 0, done.stderr)
        team = json.loads(done.stdout.decode("utf-8"))
        self.assertEqual(team["profil"], "roblox")
        self.assertEqual(len(team["roles"]), len(ft.load_team(ROOT, "roblox")["roles"]))
        bad = subprocess.run([sys.executable, script, "team", "--project", ROOT, "--profile", "inconnu"],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
        self.assertEqual(bad.returncode, 2)


class KitTest(unittest.TestCase):
    """Catalogues proposés et kit de base (section proposed de registry/allowlist.json, v0.6)."""

    def setUp(self):
        self.registry = ft.read_json(os.path.join(ROOT, "registry", "allowlist.json"))

    def test_shipped_registry_is_valid(self):
        self.assertEqual(ft.registry_problems(self.registry, ROOT), [])
        self.assertEqual((self.registry["catalogs"], self.registry["entries"]), ([], []))
        ecc = self.registry["proposed"][0]
        self.assertEqual((ecc["id"], ecc["url"], ecc["license"], ecc["profils"], ecc["coche"]),
            ("ecc", "https://github.com/affaan-m/ECC", "MIT", ["application"], True))
        self.assertEqual(len(ecc["kit"]), 8)

    def test_kit_for_profile(self):
        kit = ft.kit_for(ft.load_registry(ROOT), "application", ["Python", " typescript "])
        self.assertEqual(len(kit), 1)
        skills = {p["id"]: p["skill"] for p in kit[0]["pieces"]}
        self.assertEqual(skills, {
            "ecc/coding-standards": "metier-developpeur",
            "ecc/verification-loop": "metier-relecteur",
            "ecc/hexagonal-architecture": "metier-architecte",
            "ecc/python-patterns": "outils-langage",
            "ecc/typescript-patterns": "outils-langage",
        })
        # Chaque skill servi est bien un skill de l'équipe (noms de forge_tool.py team).
        team = {s["nom"] for s in ft.full_team(ft.load_team(ROOT, "application"))["skills"]}
        self.assertLessEqual(set(skills.values()), team)
        self.assertEqual(len(ft.kit_for(ft.load_registry(ROOT), "application")[0]["pieces"]), 8)
        self.assertEqual(ft.kit_for(ft.load_registry(ROOT), "application", [])[0]["pieces"][-1]["id"],
            "ecc/hexagonal-architecture")
        self.assertEqual(ft.kit_for(ft.load_registry(ROOT), "roblox"), [])

    def test_refused_registries(self):
        base = self.registry
        def catalog(**values):
            data = json.loads(json.dumps(base))
            data["proposed"][0].update(values)
            return data
        def piece(index, **values):
            data = json.loads(json.dumps(base))
            data["proposed"][0]["kit"][index].update(values)
            return data
        approved = json.loads(json.dumps(base))
        approved["catalogs"] = [{"id": "ecc", "type": "github-repo", "url": "https://github.com/affaan-m/ECC.git"}]
        double = json.loads(json.dumps(base))
        double["proposed"][0]["kit"].append(dict(double["proposed"][0]["kit"][0], id="ecc/autre"))
        cases = [
            ("deja-approuve", approved),
            ("commit-branche", catalog(commit="main")),
            ("commit-court", catalog(commit="4adeee67")),
            ("url-http", catalog(url="http://github.com/affaan-m/ECC")),
            ("url-autre-hote", catalog(url="https://gitlab.com/affaan-m/ECC")),
            ("url-sous-chemin", catalog(url="https://github.com/affaan-m/ECC/tree/main")),
            ("url-identifiants", catalog(url="https://user:pass@github.com/affaan-m/ECC")),
            ("profil-inconnu", catalog(profils=["inconnu"])),
            ("sans-profil", catalog(profils=[])),
            ("coche-texte", catalog(coche="oui")),
            ("propose-par-tiers", catalog(proposedBy="affaan-m")),
            ("sans-licence", catalog(license="")),
            ("id-invalide", catalog(id="../ecc")),
            ("cle-en-trop", catalog(install=True)),
            ("kit-invalide", catalog(kit="tout")),
            ("piece-autre-catalogue", piece(0, id="autre/coding-standards")),
            ("piece-kind-inconnu", piece(0, kind="mcp-server")),
            ("piece-kind-agent", piece(0, kind="agent")),
            ("piece-kind-regle", piece(0, kind="rule")),
            ("piece-sans-empreinte", piece(0, sha256="")),
            ("piece-empreinte-courte", piece(0, sha256="adafa003")),
            ("piece-chemin-remonte", piece(0, path="skills/../hooks")),
            ("piece-chemin-absolu", piece(0, path="/etc/passwd")),
            ("piece-role-inconnu", piece(0, pour={"couche": "metier", "role": "pirate"})),
            ("piece-role-sans-metier", piece(0, pour={"couche": "metier", "role": "explorateur"})),
            ("piece-outil-inconnu", piece(3, pour={"couche": "outils", "outil": "moteur", "langage": "python"})),
            ("piece-langage-invalide", piece(3, pour={"couche": "outils", "outil": "langage", "langage": "Py thon"})),
            ("piece-couche-inconnue", piece(0, pour={"couche": "conventions"})),
            ("piece-cle-en-trop", piece(0, script="install.sh")),
            ("piece-meme-place", piece(1, pour={"couche": "metier", "role": "developpeur"})),
            ("piece-id-double", double),
            ("sans-catalogs", dict(base, catalogs=None)),
            ("proposed-objet", dict(base, proposed={})),
        ]
        for label, data in cases:
            with self.subTest(cas=label):
                self.assertTrue(ft.registry_problems(data, ROOT), label)
        self.assertTrue(ft.registry_problems([], ROOT))
        # Une méthode de travail devient un skill de l'équipe : admise dans un kit.
        self.assertEqual(ft.registry_problems(piece(0, kind="methode", path="methodes/coder.md"), ROOT), [])
        self.assertTrue(ft.registry_problems(piece(0, kind="methode"), ROOT))
        self.assertTrue(ft.registry_problems(piece(0, path="skills/coding-standards/SKILL.md"), ROOT))

    def test_command_line(self):
        env = dict(os.environ, PYTHONIOENCODING="utf-8")
        script = os.path.join(ROOT, "scripts", "forge_tool.py")
        done = subprocess.run([sys.executable, script, "kit", "--project", ROOT, "--profile", "application",
            "--languages", "go"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
        self.assertEqual(done.returncode, 0, done.stderr)
        pieces = json.loads(done.stdout.decode("utf-8"))[0]["pieces"]
        self.assertEqual([p["id"] for p in pieces if p["skill"] == "outils-langage"], ["ecc/golang-patterns"])
        bad = subprocess.run([sys.executable, script, "kit", "--project", ROOT, "--profile", "inconnu"],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
        self.assertEqual(bad.returncode, 2)

    def test_broken_registry_refused_by_command(self):
        plugin = tempfile.mkdtemp(prefix="forge-plugin-")
        self.addCleanup(shutil.rmtree, plugin, True)
        shutil.copytree(os.path.join(ROOT, "skills", "generate", "teams"),
            os.path.join(plugin, "skills", "generate", "teams"))
        os.makedirs(os.path.join(plugin, "registry"))
        data = json.loads(json.dumps(self.registry))
        data["proposed"][0]["commit"] = "main"
        with open(os.path.join(plugin, "registry", "allowlist.json"), "w", encoding="utf-8") as handle:
            json.dump(data, handle)
        with self.assertRaises(ft.ForgeError):
            ft.load_registry(plugin)


MISSION = ("---\nname: mission\ndescription: Chef de projet de l'équipe.\nallowed-tools: Read, Grep, Glob\n"
            "disable-model-invocation: true\n---\n"
            "<!-- project-forge: source = profil d'équipe : application, petit -->\n# Mission\n\n"
            "## L'équipe\n\n| Rôle | Modèle | Mission | Vérifie |\n|---|---|---|---|\n"
            "| `test-runner` | haiku | Lance les tests. | oui |\n\n## Déroulé\n\n| `pas-un-role` | x |\n")
PRUDENT = "| [equipe.autonomie] | Niveau d'autonomie | prudent | entretien |\n"


class MissionTest(ProjectCase):
    """Skill du chef de projet (/mission) et niveau d'autonomie (v0.6)."""
    
    edit_perms = CheckTest.edit_perms
    
    def test_mission_roles(self):
        self.assertEqual(ft.mission_roles(MISSION), ["test-runner"])
    
    def test_conforming_mission(self):
        self.write(".claude/skills/mission/SKILL.md", MISSION)
        self.configure()
        self.assertEqual(self.problems(), [])
    
    def test_detects(self):
        cases = [
            ("lancable-par-claude", MISSION.replace("disable-model-invocation: true\n", ""),
                "disable-model-invocation: true obligatoire"),
            ("drapeau-faux", MISSION.replace("disable-model-invocation: true", "disable-model-invocation: false"),
                "disable-model-invocation: true obligatoire"),
            ("role-sans-agent", MISSION.replace("`test-runner`", "`developpeur`"), "sans agent"),
            ("role-reserve", MISSION.replace("`test-runner`", "`scout`"), "invalide ou réservé"),
            ("role-chemin", MISSION.replace("`test-runner`", "`../../x`"), "invalide ou réservé"),
            ("equipe-vide", MISSION.replace("| `test-runner` | haiku | Lance les tests. | oui |\n", ""),
                "vide ou absente"),
        ]
        for label, text, fragment in cases:
            with self.subTest(cas=label):
                self.setUp()
                self.write(".claude/skills/mission/SKILL.md", text)
                self.configure()
                self.assertProblem(fragment)
    
    def test_prudent_autonomy(self):
        self.write(".claude/profile.md", PROFILE + PRUDENT)
        self.configure()
        self.assertEqual(self.problems(), [])
        cases = [
            ("edit", lambda: self.edit_perms("allow", add="Edit"), "« Edit »"),
            ("write", lambda: self.edit_perms("allow", add="Write"), "« Write »"),
            ("commit", lambda: self.edit_perms("allow", add="Bash(git commit *)"), "git commit"),
            ("accept-edits", lambda: self.edit_perms("defaultMode", value="acceptEdits"), "acceptEdits"),
        ]
        for label, change, fragment in cases:
            with self.subTest(cas=label):
                self.setUp()
                self.write(".claude/profile.md", PROFILE + PRUDENT)
                self.configure()
                change()
                self.assertProblem(fragment)
    
    def test_equipe_autonomy_allows_edits(self):
        self.write(".claude/profile.md", PROFILE + PRUDENT.replace("prudent", "equipe"))
        self.configure()
        self.edit_perms("allow", add="Edit")
        self.assertFalse([p for p in self.problems() if "autonomie" in p])
    
    def test_shipped_template(self):
        text = ft.read_text(os.path.join(ROOT, "skills/generate/templates/mission.md")).split("-->", 1)[1]
        meta = ft.frontmatter(text.lstrip("\n"))
        self.assertEqual((meta["name"], meta["disable-model-invocation"]), ("mission", "true"))
        self.assertEqual(meta["allowed-tools"], "Read, Grep, Glob")
        self.assertIn("Trois tentatives au plus", text)


if __name__ == "__main__":
    unittest.main()
