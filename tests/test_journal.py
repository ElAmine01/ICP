# -*- coding: utf-8 -*-
"""
Tests du journal des actions sensibles (forge_common, section 5 ; v0.5).

Lancement : bash tests/run.sh   (ou : python -m unittest discover -s tests -v)

Le journal ne décide de rien : ces tests vérifient qu'il consigne les blocages et les actions
sensibles autorisées, qu'il masque les secrets, qu'il ne sort jamais du projet, et surtout
qu'un journal impossible à écrire ne change pas la décision du hook.
Les faux secrets sont assemblés à l'exécution : aucun ne figure tel quel dans le dépôt.
"""
from __future__ import annotations

import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "hooks", "lib"))

import forge_common as fc  # noqa: E402
import block_destructive  # noqa: E402

BLOCK, ALLOW = fc.EXIT_BLOCK, fc.EXIT_ALLOW


class JournalCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="forge_journal_")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.project = fc.real_path(os.path.join(self.tmp, "projet"))
        os.makedirs(os.path.join(self.project, ".claude"))
        patcher = mock.patch.dict(os.environ, {"CLAUDE_PROJECT_DIR": self.project})
        patcher.start()
        self.addCleanup(patcher.stop)

    def folder(self, *parts):
        return os.path.join(self.project, ".claude", "forge-journal", *parts)

    def entries(self):
        path = self.folder("journal.jsonl")
        if not os.path.exists(path):
            return []
        with open(path, encoding="utf-8") as handle:
            return [json.loads(line) for line in handle if line.strip()]

    def event(self, command, tool="Bash"):
        return {"tool_name": tool, "tool_input": {"command": command}, "cwd": self.project,
            "session_id": "s-1"}

    def run_hook(self, module, event):
        """Lance run_hook comme Claude Code : événement sur stdin, message sur stderr."""
        raw = json.dumps(event).encode("utf-8")
        stdin = io.TextIOWrapper(io.BytesIO(raw), encoding="utf-8")
        stderr = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
        with mock.patch.object(sys, "stdin", stdin), mock.patch.object(sys, "stderr", stderr):
            return fc.run_hook(module.NAME, module.check)


class RecordTest(JournalCase):
    def test_block_is_recorded(self):
        code = self.run_hook(block_destructive, self.event("git push --force origin main"))
        self.assertEqual(code, BLOCK)
        entries = self.entries()
        self.assertEqual(len(entries), 1)
        entry = entries[0]
        self.assertEqual(entry["decision"], "bloquée")
        self.assertEqual(entry["hook"], "block-destructive")
        self.assertEqual(entry["outil"], "Bash")
        self.assertEqual(entry["session"], "s-1")
        self.assertIn("push --force", entry["cible"])
        self.assertTrue(entry["raison"])
        self.assertFalse(entry["raison"].startswith("[project-forge"))
        self.assertRegex(entry["date"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")

    def test_sensitive_allowed_is_recorded(self):
        code = self.run_hook(block_destructive, self.event("pip install requests"))
        self.assertEqual(code, ALLOW)
        entries = self.entries()
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["decision"], "autorisée")
        self.assertEqual(entries[0]["categories"], ["dependance"])
        self.assertNotIn("raison", entries[0])

    def test_ordinary_action_is_not_recorded(self):
        for command in ("git status", "ls -la", "python -m unittest discover -s tests"):
            with self.subTest(command=command):
                self.assertEqual(self.run_hook(block_destructive, self.event(command)), ALLOW)
        self.assertEqual(self.entries(), [])
        self.assertFalse(os.path.exists(self.folder()))

    def test_only_the_owner_records_allowed_actions(self):
        raw = json.dumps(self.event("pip install requests")).encode("utf-8")
        for name in ("protect-secrets", "confine-to-project", "model-router", "fetch-allowlist"):
            with self.subTest(hook=name):
                self.assertFalse(fc.record_decision(name, ALLOW, "", raw))
        self.assertTrue(fc.record_decision("block-destructive", ALLOW, "", raw))
        self.assertEqual(len(self.entries()), 1)

    def test_web_access_is_recorded_by_fetch_allowlist(self):
        event = {"tool_name": "WebFetch", "tool_input": {"url": "https://example.com/a", "prompt": "x"},
            "cwd": self.project}
        raw = json.dumps(event).encode("utf-8")
        self.assertFalse(fc.record_decision("block-destructive", ALLOW, "", raw))
        self.assertTrue(fc.record_decision("fetch-allowlist", ALLOW, "", raw))
        entry = self.entries()[0]
        self.assertEqual((entry["outil"], entry["cible"], entry["categories"]),
            ("WebFetch", "https://example.com/a", ["reseau"]))

    def test_unreadable_event_block_is_recorded(self):
        message = "[project-forge · block-destructive] entrée illisible"
        self.assertTrue(fc.record_decision("block-destructive", BLOCK, message, b"pas du json"))
        entry = self.entries()[0]
        self.assertEqual((entry["outil"], entry["raison"]), ("?", "entrée illisible"))

    def test_each_line_is_json(self):
        for command in ("pip install a", "npm ci", "git clone https://example.com/r.git"):
            self.run_hook(block_destructive, self.event(command))
        with open(self.folder("journal.jsonl"), encoding="utf-8") as handle:
            lines = handle.read().splitlines()
        self.assertEqual(len(lines), 3)
        for line in lines:
            self.assertIsInstance(json.loads(line), dict)


class CategoriesTest(JournalCase):
    CASES = [
        ("python -m pip install x", "Bash", ["dependance"]),
        ("py -m pip install x", "PowerShell", ["dependance"]),
        ("npm ci", "Bash", ["dependance"]),
        ("npx create-thing app", "Bash", ["dependance"]),
        ("cargo add serde", "Bash", ["dependance"]),
        ("winget install Git.Git", "PowerShell", ["dependance"]),
        ("npm run build", "Bash", []),
        ("pip list", "Bash", []),
        ("git clone https://example.com/r.git", "Bash", ["reseau"]),
        ("git -C sub pull", "Bash", ["reseau"]),
        ("git commit -m x", "Bash", []),
        ("curl -sS https://example.com", "Bash", ["reseau"]),
        ("Invoke-WebRequest https://example.com", "PowerShell", ["reseau"]),
        ("python scripts/forge_tool.py adopt --id x", "Bash", ["adoption-skill"]),
        ("python scripts/forge_quarantine.py fetch --id x", "Bash", ["reseau"]),
        ("pip install a; curl https://example.com; pip install b", "Bash", ["dependance", "reseau"]),
        ("cd sub && npm install", "Bash", ["dependance"]),
    ]

    def test_categories(self):
        ctx = fc.Context(self.project)
        for command, tool, expected in self.CASES:
            with self.subTest(command=command):
                self.assertEqual(fc.sensitive_categories(self.event(command, tool), ctx), expected)

    def test_web_tools(self):
        ctx = fc.Context(self.project)
        for tool in ("WebFetch", "WebSearch"):
            event = {"tool_name": tool, "tool_input": {"query": "q"}}
            self.assertEqual(fc.sensitive_categories(event, ctx), ["reseau"])


class RedactTest(unittest.TestCase):
    def secrets(self):
        """(texte, secret qui ne doit plus apparaître) ; assemblés ici pour ne rien versionner."""
        key = "sk-" + "a1B2" * 6
        github = "gh" + "p_" + "Zy9" * 12
        aws = "AK" + "IA" + "Q" * 16
        slack = "xo" + "xb-" + "1234567890-abc"
        jwt = "ey" + "J" + "h" * 10 + "." + "p" * 12 + "." + "s" * 12
        pem = "-----BEGIN RSA " + "PRIVATE KEY-----\nMIIB" + "x" * 30 + "\n-----END RSA PRIVATE KEY-----"
        return [
            ("export OPENAI=" + key, key),
            ("git push https://" + github + "@github.com/o/r", github),
            ("aws configure set aws_access_key_id " + aws, aws),
            ("curl -H 'Authorization: " + slack + "'", slack),
            ("curl -H 'Authorization: Bearer " + "T0k3n" * 4 + "'", "T0k3n" * 4),
            ("git clone https://moi:" + "MotDePasse42" + "@example.com/r.git", "MotDePasse42"),
            ("mysql --password=" + "Tr3sS3cret", "Tr3sS3cret"),
            ("mysql --password " + "Tr3sS3cret", "Tr3sS3cret"),
            ("export API_KEY=" + "zz99zz99zz", "zz99zz99zz"),
            ("$env:GITHUB_TOKEN = \"" + "abcdef123456" + "\"", "abcdef123456"),
            ("{\"client_secret\": \"" + "q1w2e3r4t5" + "\"}", "q1w2e3r4t5"),
            ("echo " + jwt, jwt),
            ("cat <<EOF\n" + pem + "\nEOF", "MIIB"),
        ]

    def test_secrets_are_masked(self):
        for text, secret in self.secrets():
            with self.subTest(text=text[:20]):
                masked = fc.redact(text)
                self.assertNotIn(secret, masked)
                self.assertIn(fc.MASK, masked)

    def test_ordinary_text_is_kept(self):
        for text in ("git push origin main", "pip install requests==2.32.3", "ls -la /tmp",
            "python -m unittest discover -s tests"):
            self.assertEqual(fc.redact(text), text)

    def test_mask_before_truncation(self):
        key = "sk-" + "Q" * 40
        text = "echo " + "x" * (fc.JOURNAL_FIELD_LIMIT - 12) + " " + key
        entry = fc.journal_entry("block-destructive", "bloquée",
            {"tool_name": "Bash", "tool_input": {"command": text}})
        self.assertNotIn("sk-QQQ", entry["cible"])
        self.assertLessEqual(len(entry["cible"]), fc.JOURNAL_FIELD_LIMIT)


class SafetyTest(JournalCase):
    def test_nothing_created_without_claude_dir(self):
        os.rmdir(os.path.join(self.project, ".claude"))
        self.assertEqual(self.run_hook(block_destructive, self.event("git push --force")), BLOCK)
        self.assertFalse(os.path.exists(os.path.join(self.project, ".claude")))

    def test_folder_ignores_itself(self):
        fc.write_journal(self.project, {"x": 1})
        with open(self.folder(".gitignore"), encoding="utf-8") as handle:
            lines = [line.strip() for line in handle]
        self.assertIn("*", lines)

    def test_rotation(self):
        with mock.patch.object(fc, "JOURNAL_MAX_BYTES", 200):
            for index in range(20):
                self.assertTrue(fc.write_journal(self.project, {"n": index, "pad": "y" * 30}))
        self.assertTrue(os.path.isfile(self.folder("journal.1.jsonl")))
        self.assertLess(os.path.getsize(self.folder("journal.jsonl")), 200 + 60)
        self.assertEqual(sorted(os.listdir(self.folder())), [".gitignore", "journal.1.jsonl", "journal.jsonl"])

    def test_unwritable_journal_keeps_the_decision(self):
        # Un fichier à la place du dossier : toute écriture échoue.
        with open(self.folder(), "w", encoding="utf-8") as handle:
            handle.write("pas un dossier")
        self.assertEqual(self.run_hook(block_destructive, self.event("git push --force origin main")), BLOCK)
        self.assertEqual(self.run_hook(block_destructive, self.event("pip install requests")), ALLOW)
        self.assertEqual(self.run_hook(block_destructive, self.event("git status")), ALLOW)

    def test_journal_error_never_raises(self):
        with mock.patch.object(fc, "write_journal", side_effect=RuntimeError("panne")):
            self.assertEqual(self.run_hook(block_destructive, self.event("git push --force origin main")), BLOCK)
            self.assertEqual(self.run_hook(block_destructive, self.event("pip install requests")), ALLOW)
        with mock.patch.object(fc, "sensitive_categories", side_effect=RuntimeError("panne")):
            self.assertEqual(self.run_hook(block_destructive, self.event("pip install requests")), ALLOW)

    def test_symlinks_are_not_followed(self):
        outside = os.path.join(self.tmp, "dehors.txt")
        with open(outside, "w", encoding="utf-8") as handle:
            handle.write("intact")
        os.makedirs(self.folder())
        try:
            os.symlink(outside, self.folder("journal.jsonl"))
        except (OSError, NotImplementedError):
            self.skipTest("liens symboliques indisponibles sur ce système")
        self.assertFalse(fc.write_journal(self.project, {"x": 1}))
        with open(outside, encoding="utf-8") as handle:
            self.assertEqual(handle.read(), "intact")


if __name__ == "__main__":
    unittest.main()
