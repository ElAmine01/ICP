# -*- coding: utf-8 -*-
"""
Vérifie que les fichiers générés depuis .forge-build/ correspondent à leur source.

Si ce test échoue : modifier la source dans .forge-build/, puis régénérer avec
  python .forge-build/indent.py <source> <fichier généré>
(voir .forge-build/README.md).
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD = os.path.join(ROOT, ".forge-build")

# source dans .forge-build/ -> fichier généré (relatif à la racine du dépôt)
GENERATED = {
    "forge_common.src": "hooks/lib/forge_common.py",
    "test_build.src": "tests/test_build.py",
    "model_router.src": "hooks/lib/model_router.py",
    "test_model_router.src": "tests/test_model_router.py",
    "test_components.src": "tests/test_components.py",
    "forge_tool.src": "scripts/forge_tool.py",
    "test_forge_tool.src": "tests/test_forge_tool.py",
    "forge_quarantine.src": "scripts/forge_quarantine.py",
    "test_forge_quarantine.src": "tests/test_forge_quarantine.py",
    "fetch_allowlist.src": "hooks/lib/fetch_allowlist.py",
    "test_fetch_allowlist.src": "tests/test_fetch_allowlist.py",
    "test_journal.src": "tests/test_journal.py",
    "confine_to_project.src": "hooks/lib/confine_to_project.py",
    "test_hooks.src": "tests/test_hooks.py",
    "forge_lessons.src": "scripts/forge_lessons.py",
    "test_forge_lessons.src": "tests/test_forge_lessons.py",
}


class BuildTest(unittest.TestCase):
    def test_generated_files_match_sources(self):
        for source, target in GENERATED.items():
            with self.subTest(source=source):
                with tempfile.TemporaryDirectory() as tmp:
                    output = os.path.join(tmp, "out.py")
                    subprocess.run([sys.executable, os.path.join(BUILD, "indent.py"),
                            os.path.join(BUILD, source), output],
                        check=True, stdout=subprocess.DEVNULL)
                    with open(output, "rb") as handle:
                        expected = handle.read().replace(b"\r\n", b"\n")
                with open(os.path.join(ROOT, target), "rb") as handle:
                    # Fins de ligne ignorées : un checkout Windows (core.autocrlf) peut donner du CRLF.
                    actual = handle.read().replace(b"\r\n", b"\n")
                self.assertTrue(actual == expected,
                        "{} ne correspond plus à .forge-build/{} : régénérez-le.".format(target, source))


if __name__ == "__main__":
    unittest.main()
