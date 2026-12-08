# -*- coding: utf-8 -*-
"""
Tests du hook model-router (Python standard, unittest).

Lancement : bash tests/run.sh   (ou : python -m unittest discover -s tests -v)
Les messages d'échec ne citent que l'étiquette du cas.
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

import forge_common as fc  # noqa: E402
import model_router  # noqa: E402
from test_hooks import find_bash  # noqa: E402

BLOCK, ALLOW = fc.EXIT_BLOCK, fc.EXIT_ALLOW
P = "project-forge:"

# Répartition attendue : VISION.md, section 6.
EXPECTED_MODELS = {"advisor": "opus", "analyst": "sonnet", "explorer": "haiku", "generator": "sonnet",
        "researcher": "sonnet", "reviewer": "sonnet", "scout": "haiku", "security": "opus"}


def agent_event(subagent_type=None, model=None, caller=None, tool="Agent"):
    data = {"description": "test", "prompt": "test"}
    if subagent_type is not None:
        data["subagent_type"] = subagent_type
    if model is not None:
        data["model"] = model
    event = {"hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": data,
            "cwd": ROOT, "session_id": "test"}
    if caller is not None:
        event["agent_id"] = "agent-123"
        event["agent_type"] = caller
    return event


CASES = [
    # --- Depuis la conversation principale ---------------------------------------------------
    ("principal-explorer-sans-modele", agent_event(P + "explorer"), ALLOW),
    ("principal-explorer-son-modele", agent_event(P + "explorer", "haiku"), ALLOW),
    ("principal-explorer-casse", agent_event(P + "explorer", "Haiku"), ALLOW),
    ("principal-explorer-autre-modele", agent_event(P + "explorer", "opus"), BLOCK),
    ("principal-explorer-inherit", agent_event(P + "explorer", "inherit"), BLOCK),
    ("principal-security-sans-modele", agent_event(P + "security"), ALLOW),
    ("principal-security-degrade", agent_event(P + "security", "haiku"), BLOCK),
    ("principal-analyst-sonnet", agent_event(P + "analyst", "sonnet"), ALLOW),
    ("principal-analyst-opus", agent_event(P + "analyst", "opus"), BLOCK),
    ("principal-agent-inconnu", agent_event(P + "inconnu"), BLOCK),
    ("principal-prefixe-casse", agent_event("Project-Forge:explorer"), ALLOW),
    ("principal-prefixe-casse-opus", agent_event("Project-Forge:Explorer", "opus"), BLOCK),
    ("principal-agent-utilisateur", agent_event("code-reviewer", "opus"), ALLOW),
    ("principal-agent-integre", agent_event("Explore", "haiku"), ALLOW),
    ("principal-sans-type", agent_event(None, "opus"), ALLOW),
    ("principal-ancien-outil-task", agent_event(P + "explorer", "opus", tool="Task"), BLOCK),
    ("principal-modele-vide", agent_event(P + "reviewer", ""), ALLOW),
    # --- Depuis analyst : seulement des explorer ---------------------------------------------
    ("analyst-explorer", agent_event(P + "explorer", caller=P + "analyst"), ALLOW),
    ("analyst-explorer-haiku", agent_event(P + "explorer", "haiku", caller=P + "analyst"), ALLOW),
    ("analyst-explorer-opus", agent_event(P + "explorer", "opus", caller=P + "analyst"), BLOCK),
    ("analyst-generator", agent_event(P + "generator", caller=P + "analyst"), BLOCK),
    ("analyst-security", agent_event(P + "security", caller=P + "analyst"), BLOCK),
    ("analyst-agent-integre", agent_event("general-purpose", caller=P + "analyst"), BLOCK),
    ("analyst-sans-type", agent_event(None, caller=P + "analyst"), BLOCK),
    ("analyst-nom-court", agent_event("explorer", caller=P + "analyst"), BLOCK),
    # --- Depuis les autres agents du plugin : aucun lancement -------------------------------
    ("explorer-explorer", agent_event(P + "explorer", caller=P + "explorer"), BLOCK),
    ("scout-security", agent_event(P + "security", caller=P + "scout"), BLOCK),
    ("reviewer-utilisateur", agent_event("code-reviewer", caller=P + "reviewer"), BLOCK),
    # --- Depuis un agent de l'utilisateur : seules les règles 2 et 3 s'appliquent ----------
    ("utilisateur-explorer", agent_event(P + "explorer", caller="code-reviewer"), ALLOW),
    ("utilisateur-explorer-opus", agent_event(P + "explorer", "opus", caller="code-reviewer"), BLOCK),
    # --- agent_type sans agent_id : session --agent, pas un sous-agent ----------------------
    ("session-agent-type-seul", dict(agent_event(P + "explorer"), agent_type=P + "scout"), ALLOW),
    # --- Autres outils : non concernés --------------------------------------------------------
    ("autre-outil", {"tool_name": "Read", "tool_input": {"file_path": "x"}, "cwd": ROOT}, ALLOW),
]


class ModelRouterTest(unittest.TestCase):
    def test_cases(self):
        ctx = fc.Context(ROOT, cwd=ROOT)
        for label, event, expected in CASES:
            with self.subTest(cas=label):
                code, message = fc.evaluate_event(model_router.NAME, model_router.check, event, ctx)
                self.assertEqual(code, expected, "cas {} : code {}".format(label, code))
                if expected == BLOCK:
                    self.assertTrue(message.startswith("[project-forge · model-router]"), label)
    
    def test_fail_closed(self):
        ctx = fc.Context(ROOT, cwd=ROOT)
        bad = [
            ("sans-tool-input", {"tool_name": "Agent", "cwd": ROOT}),
            ("type-non-texte", agent_event(3)),
            ("modele-non-texte", agent_event(P + "explorer", 4)),
        ]
        for label, event in bad:
            with self.subTest(cas=label):
                code, _ = fc.evaluate_event(model_router.NAME, model_router.check, event, ctx)
                self.assertEqual(code, BLOCK, label)
        for label, raw in (("vide", b""), ("pas-json", b"{oops")):
            with self.subTest(cas=label):
                code, _ = fc.evaluate(model_router.NAME, model_router.check, raw)
                self.assertEqual(code, BLOCK, label)
    
    def test_broken_plugin_blocks(self):
        """Agents illisibles ou incomplets : tout lancement d'agent est bloqué."""
        with tempfile.TemporaryDirectory() as root:
            os.makedirs(os.path.join(root, "agents"))
            os.makedirs(os.path.join(root, ".claude-plugin"))
            with open(os.path.join(root, ".claude-plugin", "plugin.json"), "w") as handle:
                json.dump({"name": "project-forge"}, handle)
            with open(os.path.join(root, "agents", "x.md"), "w") as handle:
                handle.write("---\nname: x\n---\n")  # pas de modèle
            with self.assertRaises(fc.HookError):
                model_router.agent_models(root)


class AgentTableTest(unittest.TestCase):
    """Les fichiers agents/*.md respectent VISION.md, section 6 (le hook s'y fie)."""
    
    def test_models_match_vision(self):
        self.assertEqual(model_router.agent_models(), EXPECTED_MODELS)
    
    def test_plugin_name(self):
        self.assertEqual(model_router.plugin_name(), "project-forge")
    
    def test_only_analyst_has_agent_tool(self):
        folder = os.path.join(ROOT, "agents")
        for entry in sorted(os.listdir(folder)):
            meta = model_router.read_frontmatter(os.path.join(folder, entry))
            tools = [t.strip() for t in meta.get("tools", "").split(",")]
            denied = [t.strip() for t in meta.get("disallowedTools", "").split(",")]
            with self.subTest(agent=meta["name"]):
                if meta["name"] == "analyst":
                    self.assertIn("Agent", tools)
                else:
                    self.assertNotIn("Agent", tools)
                    if meta["name"] != "reviewer":
                        self.assertIn("Agent", denied)


class ModelRouterEndToEndTest(unittest.TestCase):
    def test_script(self):
        bash = find_bash()
        if not bash:
            self.skipTest("bash introuvable")
        env = dict(os.environ, CLAUDE_PROJECT_DIR=ROOT)
        cases = [
            ("autorise", agent_event(P + "explorer"), ALLOW),
            ("bloque", agent_event(P + "explorer", "opus"), BLOCK),
            ("bloque-appelant", agent_event(P + "generator", caller=P + "analyst"), BLOCK),
        ]
        for label, event, expected in cases:
            with self.subTest(cas=label):
                result = subprocess.run([bash, os.path.join(HOOKS, "model-router.sh")],
                        input=json.dumps(event).encode("utf-8"), stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE, env=env, timeout=60)
                self.assertEqual(result.returncode, expected, label)


if __name__ == "__main__":
    unittest.main()
