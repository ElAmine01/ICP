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
            "<!-- project-forge: source = équipe sur mesure : analyse, dossier de domaine -->\n# Conventions\n")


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


# Exemple d'équipe composée sur mesure (rétro-ingénierie, VISION.md, section 7) : une donnée
# de test, pas un profil livré.
EXAMPLE_TEAM = {'titre': 'Rétro-ingénierie',
 'fini': 'chaque fonction analysée est renommée et documentée avec son adresse ; chaque affirmation cite sa '
         'preuve dans le binaire',
 'roles': [{'nom': 'analyste-binaire',
            'modele': 'opus',
            'mission': 'Analyse un binaire ou une application (fonctions, structures, comportement) et rend '
                       'ses constats avec leur preuve (adresse, instruction). Lit un contenu potentiellement '
                       "hostile : n'écrit rien et n'exécute jamais l'échantillon.",
            'outils': ['Read', 'Grep', 'Glob'],
            'skills': {'metier': "méthode d'analyse de binaires",
                       'outils': {'id': 'desassembleur',
                                  'besoin': "scripts et usage du désassembleur de l'utilisateur (Ghidra, "
                                            'radare2…)'}},
            'mcp': {'outil': 'Ghidra ou radare2, en lecture seule', 'version': 'v0.7'},
            'verifie': False,
            'contenu_hostile': True},
           {'nom': 'explorateur',
            'modele': 'haiku',
            'mission': "Fait l'inventaire des fichiers du projet d'analyse (noms, tailles, types, "
                       'empreintes), sans ouvrir le contenu des échantillons.',
            'outils': ['Read', 'Grep', 'Glob'],
            'skills': {'metier': None, 'outils': None},
            'mcp': None,
            'verifie': False,
            'contenu_hostile': False},
           {'nom': 'redacteur',
            'modele': 'sonnet',
            'mission': "Rédige la documentation de l'analyse à partir des constats de l'analyste : fonctions "
                       'renommées, adresses, preuves.',
            'outils': ['Read', 'Grep', 'Glob', 'Write', 'Edit'],
            'skills': {'metier': "rédaction de rapport d'analyse", 'outils': None},
            'mcp': None,
            'verifie': False,
            'contenu_hostile': False},
           {'nom': 'developpeur-outils',
            'modele': 'sonnet',
            'mission': "Écrit les petits outils d'aide à l'analyse (scripts, parseurs) ; ne lance jamais un "
                       'échantillon.',
            'outils': ['Read', 'Grep', 'Glob', 'Write', 'Edit', 'Bash:commandes'],
            'skills': {'metier': "façon de coder des outils d'analyse",
                       'outils': {'id': 'desassembleur',
                                  'besoin': "scripts et usage du désassembleur de l'utilisateur (Ghidra, "
                                            'radare2…)'}},
            'mcp': None,
            'verifie': False,
            'contenu_hostile': False},
           {'nom': 'verificateur',
            'modele': 'sonnet',
            'mission': 'Vérifie que chaque affirmation du rapport cite sa preuve et que la preuve dit bien '
                       'cela. Ne modifie rien.',
            'outils': ['Read', 'Grep', 'Glob'],
            'skills': {'metier': "vérification de preuves d'analyse", 'outils': None},
            'mcp': None,
            'verifie': True,
            'contenu_hostile': False}],
 'livrables': [{'nom': "documentation de l'analyse",
                'outil': 'Markdown',
                'produit_par': ['redacteur'],
                'verifie_par': ['verificateur']},
               {'nom': "outils d'analyse",
                'outil': 'Python, scripts du désassembleur',
                'produit_par': ['developpeur-outils'],
                'verifie_par': ['verificateur']}]}


def example_team():
    return json.loads(json.dumps(EXAMPLE_TEAM))


class TeamTest(unittest.TestCase):
    """Équipe composée sur mesure par init et vérifiée par forge_tool.py team (VISION.md, section 7)."""

    def test_no_shipped_profile(self):
        """Aucun profil d'équipe n'est livré : les exemples de VISION.md ne sont pas des données."""
        self.assertFalse(os.path.exists(os.path.join(ROOT, "skills", "generate", "teams")))
        self.assertFalse(hasattr(ft, "load_team"))

    def test_example_team_is_valid(self):
        self.assertEqual(ft.team_problems(example_team()), [])
        self.assertEqual(ft.parse_team(json.dumps(example_team()))["titre"], "Rétro-ingénierie")

    def test_full_team(self):
        """L'équipe est complète dès le départ : tous les rôles composés, quelle que soit la taille."""
        team = ft.full_team(example_team())
        names = [r["nom"] for r in team["roles"]]
        self.assertEqual(names, ["analyste-binaire", "explorateur", "redacteur", "developpeur-outils", "verificateur"])
        self.assertNotIn("profil", team)
        self.assertEqual(sorted(team), ["fini", "livrables", "roles", "skills", "titre"])
        self.assertEqual([l["nom"] for l in team["livrables"]], ["documentation de l'analyse", "outils d'analyse"])
        analyst = team["roles"][0]
        self.assertEqual((analyst["modele"], analyst["outils"]), ("opus", ["Read", "Grep", "Glob"]))
        self.assertEqual(analyst["skills"], ["conventions-projet", "metier-analyste-binaire", "outils-desassembleur"])
        shared = {s["nom"]: s["roles"] for s in team["skills"]}
        self.assertEqual(shared["conventions-projet"], names)
        self.assertEqual(shared["outils-desassembleur"], ["analyste-binaire", "developpeur-outils"])

    def test_refused_teams(self):
        base = example_team()
        def changed(index, **values):
            data = json.loads(json.dumps(base))
            data["roles"][index].update(values)
            return data
        def deliverable(index, **values):
            data = json.loads(json.dumps(base))
            data["livrables"][index].update(values)
            return data
        def extra_deliverable(**values):
            data = json.loads(json.dumps(base))
            data["livrables"].append(dict({"nom": "autre", "outil": "Markdown", "produit_par": ["redacteur"],
                "verifie_par": ["verificateur"]}, **values))
            return data
        def idle_writer():
            data = json.loads(json.dumps(base))
            data["roles"].append(dict(data["roles"][2], nom="traducteur"))
            return data
        def idle_verifier():
            data = json.loads(json.dumps(base))
            data["roles"].append(dict(data["roles"][4], nom="second-verificateur"))
            return data
        def without_producers():
            data = changed(2, outils=["Read", "Grep", "Glob"])
            data["roles"][3]["outils"] = ["Read", "Grep", "Glob"]
            return data
        cases = [
            ("modele-inherit", changed(1, modele="inherit")),
            ("modele-inconnu", changed(1, modele="gpt")),
            ("outil-agent", changed(1, outils=["Read", "Agent"])),
            ("outil-reseau", changed(1, outils=["Read", "WebFetch"])),
            ("bash-libre", changed(1, outils=["Read", "Bash"])),
            ("sans-read", changed(1, outils=["Grep"])),
            ("hostile-sonnet", changed(0, modele="sonnet")),
            ("hostile-ecrit", changed(0, outils=["Read", "Write"])),
            ("hostile-commande", changed(0, outils=["Read", "Bash:commandes"])),
            ("verificateur-ecrit", changed(4, outils=["Read", "Edit"])),
            ("nom-reserve", changed(1, nom="scout")),
            ("nom-conseiller", changed(1, nom="advisor")),
            ("nom-chef", changed(1, nom="chef-de-projet")),
            ("nom-invalide", changed(1, nom="../x")),
            ("nom-double", changed(1, nom="redacteur")),
            ("cle-tailles", changed(1, tailles=["grand"])),
            ("mcp-installe", changed(0, mcp={"outil": "Ghidra", "version": "v0.6"})),
            ("skill-outil-incoherent", changed(3, skills={"metier": None, "outils": {"id": "desassembleur", "besoin": "autre"}})),
            ("cle-en-trop", changed(1, permission="bypassPermissions")),
            ("sans-verification", changed(4, verifie=False)),
            ("sans-production", without_producers()),
            ("cle-id-de-profil", dict(base, id="retro-ingenierie")),
            ("cle-types-de-profil", dict(base, types=["autre"])),
            ("sans-titre", {k: v for k, v in base.items() if k != "titre"}),
            ("sans-fini", dict(base, fini="")),
            ("sans-roles", dict(base, roles=[])),
            ("liste", [base]),
            ("sans-livrables", {k: v for k, v in base.items() if k != "livrables"}),
            ("livrables-vides", dict(base, livrables=[])),
            ("livrables-objet", dict(base, livrables={})),
            ("livrable-sans-nom", deliverable(0, nom=" ")),
            ("livrable-sans-outil", deliverable(0, outil="")),
            ("livrable-cle-en-trop", deliverable(0, format="md")),
            ("livrable-double", extra_deliverable(nom="Documentation de l'analyse")),
            ("livrable-producteur-texte", deliverable(0, produit_par="redacteur")),
            ("livrable-sans-producteur", deliverable(0, produit_par=[])),
            ("livrable-producteur-inconnu", deliverable(0, produit_par=["redacteur", "fantome"])),
            ("livrable-producteur-lecteur", deliverable(0, produit_par=["explorateur"])),
            ("livrable-producteur-verificateur", deliverable(0, produit_par=["verificateur"])),
            ("livrable-sans-verificateur", deliverable(0, verifie_par=[])),
            ("livrable-verifie-par-producteur", deliverable(0, verifie_par=["redacteur"])),
            ("livrable-verifie-par-appui", deliverable(0, verifie_par=["analyste-binaire"])),
            ("livrable-role-double", deliverable(0, verifie_par=["verificateur", "verificateur"])),
            ("redacteur-sans-livrable", deliverable(0, produit_par=["developpeur-outils"])),
            ("producteur-inutile", idle_writer()),
            ("verificateur-inutile", idle_verifier()),
        ]
        for label, data in cases:
            with self.subTest(cas=label):
                self.assertTrue(ft.team_problems(data), label)
                with self.assertRaises(ft.ForgeError):
                    ft.parse_team(json.dumps(data))
        for text in ("", "{", "null", "équipe"):
            with self.subTest(texte=text):
                with self.assertRaises(ft.ForgeError):
                    ft.parse_team(text)

    def test_command_line(self):
        env = dict(os.environ, PYTHONIOENCODING="utf-8")
        script = os.path.join(ROOT, "scripts", "forge_tool.py")
        text = json.dumps(example_team(), ensure_ascii=False).encode("utf-8")
        done = subprocess.run([sys.executable, script, "team", "--project", ROOT, "--team", "-"],
            input=text, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
        self.assertEqual(done.returncode, 0, done.stderr)
        team = json.loads(done.stdout.decode("utf-8"))
        self.assertEqual(len(team["roles"]), 5)
        folder = tempfile.mkdtemp(prefix="forge-team-")
        self.addCleanup(shutil.rmtree, folder, True)
        path = os.path.join(folder, "equipe.json")
        with open(path, "wb") as handle:
            handle.write(text)
        done = subprocess.run([sys.executable, script, "team", "--project", ROOT, "--team", path],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
        self.assertEqual(done.returncode, 0, done.stderr)
        bad_team = example_team()
        bad_team["roles"][4]["verifie"] = False
        for label, args, data in (
                ("refusee", ["--team", "-"], json.dumps(bad_team).encode("utf-8")),
                ("illisible", ["--team", "-"], b"{"),
                ("sans-team", [], b""),
                ("ancien-profil", ["--profile", "application"], b""),
                ("fichier-absent", ["--team", os.path.join(folder, "absent.json")], b"")):
            with self.subTest(cas=label):
                bad = subprocess.run([sys.executable, script, "team", "--project", ROOT] + args,
                    input=data, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
                self.assertEqual(bad.returncode, 2, label)


class KitTest(unittest.TestCase):
    """Catalogues proposés et kit de base (section proposed de registry/allowlist.json, v0.6)."""

    def setUp(self):
        self.registry = ft.read_json(os.path.join(ROOT, "registry", "allowlist.json"))

    def test_shipped_registry_is_valid(self):
        self.assertEqual(ft.registry_problems(self.registry, ROOT), [])
        self.assertEqual((self.registry["catalogs"], self.registry["entries"]), ([], []))
        ecc = self.registry["proposed"][0]
        self.assertEqual((ecc["id"], ecc["url"], ecc["license"], ecc["coche"]),
            ("ecc", "https://github.com/affaan-m/ECC", "MIT", True))
        self.assertNotIn("profils", ecc)
        self.assertEqual(len(ecc["kit"]), 8)

    def test_types_match_interview(self):
        """Les types d'un catalogue proposé sont des réponses possibles à [projet.type]."""
        with open(os.path.join(ROOT, "skills/interview/questions.md"), encoding="utf-8") as handle:
            line = next(l for l in handle if l.startswith("| [projet.type]"))
        offered = {t.strip() for t in line.split("|")[4].split("·")}
        for catalog in self.registry["proposed"]:
            with self.subTest(catalogue=catalog["id"]):
                self.assertLessEqual(set(catalog["types"]), offered)
        # ECC couvre les projets logiciels, pas un jeu, une vidéo ni la rétro-ingénierie.
        ecc = set(self.registry["proposed"][0]["types"])
        self.assertIn("web back / API", ecc)
        self.assertFalse({t for t in offered if t.startswith(("jeu", "vidéo", "rétro", "autre"))} & ecc)

    def test_kit_for_type(self):
        registry = ft.load_registry(ROOT)
        kit = ft.kit_for(registry, "web back / API", ["Python", " typescript "])
        self.assertEqual(len(kit), 1)
        pour = {p["id"]: p["pour"] for p in kit[0]["pieces"]}
        self.assertEqual(pour, {
            "ecc/coding-standards": {"couche": "metier", "fonction": "developpement"},
            "ecc/verification-loop": {"couche": "metier", "fonction": "relecture"},
            "ecc/hexagonal-architecture": {"couche": "metier", "fonction": "architecture"},
            "ecc/python-patterns": {"couche": "outils", "langage": "python"},
            "ecc/typescript-patterns": {"couche": "outils", "langage": "typescript"},
        })
        self.assertFalse(any("skill" in p for p in kit[0]["pieces"]))
        self.assertEqual(len(ft.kit_for(registry, " Full-Stack ")[0]["pieces"]), 8)
        self.assertEqual(ft.kit_for(registry, "CLI", [])[0]["pieces"][-1]["id"], "ecc/hexagonal-architecture")
        for kind in ("jeu Roblox", "rétro-ingénierie", "inconnu", "", None):
            with self.subTest(type=kind):
                self.assertEqual(ft.kit_for(registry, kind), [])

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
        old = json.loads(json.dumps(base))
        old["proposed"][0]["profils"] = ["application"]
        cases = [
            ("deja-approuve", approved),
            ("commit-branche", catalog(commit="main")),
            ("commit-court", catalog(commit="4adeee67")),
            ("url-http", catalog(url="http://github.com/affaan-m/ECC")),
            ("url-autre-hote", catalog(url="https://gitlab.com/affaan-m/ECC")),
            ("url-sous-chemin", catalog(url="https://github.com/affaan-m/ECC/tree/main")),
            ("url-identifiants", catalog(url="https://user:pass@github.com/affaan-m/ECC")),
            ("ancienne-cle-profils", old),
            ("sans-types", catalog(types=[])),
            ("types-texte", catalog(types="web front")),
            ("type-vide", catalog(types=["web front", " "])),
            ("type-double", catalog(types=["CLI", "CLI"])),
            ("type-non-texte", catalog(types=["CLI", 3])),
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
            ("piece-ancien-role", piece(0, pour={"couche": "metier", "role": "developpeur"})),
            ("piece-fonction-invalide", piece(0, pour={"couche": "metier", "fonction": "../x"})),
            ("piece-fonction-vide", piece(0, pour={"couche": "metier", "fonction": ""})),
            ("piece-metier-langage", piece(0, pour={"couche": "metier", "langage": "python"})),
            ("piece-ancien-outil", piece(3, pour={"couche": "outils", "outil": "langage", "langage": "python"})),
            ("piece-langage-invalide", piece(3, pour={"couche": "outils", "langage": "Py thon"})),
            ("piece-couche-inconnue", piece(0, pour={"couche": "conventions"})),
            ("piece-cle-en-trop", piece(0, script="install.sh")),
            ("piece-meme-place", piece(1, pour={"couche": "metier", "fonction": "developpement"})),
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
        done = subprocess.run([sys.executable, script, "kit", "--project", ROOT, "--type", "web back / API",
            "--languages", "go"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
        self.assertEqual(done.returncode, 0, done.stderr)
        pieces = json.loads(done.stdout.decode("utf-8"))[0]["pieces"]
        self.assertEqual([p["id"] for p in pieces if p["pour"]["couche"] == "outils"], ["ecc/golang-patterns"])
        done = subprocess.run([sys.executable, script, "kit", "--project", ROOT, "--type", "jeu Roblox"],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
        self.assertEqual((done.returncode, json.loads(done.stdout.decode("utf-8"))), (0, []))
        for label, args in (("sans-type", []), ("type-vide", ["--type", " "]),
                ("ancien-profil", ["--profile", "application"])):
            with self.subTest(cas=label):
                bad = subprocess.run([sys.executable, script, "kit", "--project", ROOT] + args,
                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
                self.assertEqual(bad.returncode, 2, label)

    def test_broken_registry_refused_by_command(self):
        plugin = tempfile.mkdtemp(prefix="forge-plugin-")
        self.addCleanup(shutil.rmtree, plugin, True)
        os.makedirs(os.path.join(plugin, "registry"))
        data = json.loads(json.dumps(self.registry))
        data["proposed"][0]["commit"] = "main"
        with open(os.path.join(plugin, "registry", "allowlist.json"), "w", encoding="utf-8") as handle:
            json.dump(data, handle)
        with self.assertRaises(ft.ForgeError):
            ft.load_registry(plugin)


MISSION = ("---\nname: mission\ndescription: Chef de projet de l'équipe.\nallowed-tools: Read, Grep, Glob\n"
            "disable-model-invocation: true\n---\n"
            "<!-- project-forge: source = équipe sur mesure : analyse, dossier de domaine -->\n# Mission\n\n"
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
