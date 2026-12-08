"""README anglais (référence) et traductions de docs/<langue>/README.md.

Vérifie que chaque traduction garde la structure de l'anglais (mêmes sections, mêmes blocs de
code, mêmes lignes de tableau), propose toutes les langues dans sa barre de langues, que ses
liens relatifs mènent à un fichier existant et que son sommaire mène à ses propres titres.
"""

import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENGLISH = "README.md"
TRANSLATIONS = ["docs/fr/README.md", "docs/es/README.md", "docs/de/README.md",
        "docs/pt-BR/README.md", "docs/zh-CN/README.md", "docs/ja/README.md"]
ALL = [ENGLISH] + TRANSLATIONS

LINK_RE = re.compile(r"""(?:href|src)="([^"]+)"|\]\(([^)\s]+)\)""")
HEADING_RE = re.compile(r"^(#{2,3}) (.+)$", re.M)


def read(relative):
    with open(os.path.join(ROOT, relative), encoding="utf-8") as handle:
        return handle.read()


def without_code(text):
    """Le texte hors des blocs de code (un # n'y est pas un titre)."""
    return re.sub(r"^```.*?^```", "", text, flags=re.M | re.S)


def anchor(title):
    """Ancre que GitHub donne à un titre : minuscules, ponctuation retirée, espaces en tirets."""
    title = re.sub(r"`", "", title.strip().lower())
    title = re.sub(r"[^\w\- ]", "", title)
    return title.replace(" ", "-")


def links(text):
    return [a or b for a, b in LINK_RE.findall(text)]


class ReadmeTest(unittest.TestCase):

    def test_every_readme_exists(self):
        for path in ALL:
            with self.subTest(readme=path):
                self.assertTrue(os.path.isfile(os.path.join(ROOT, path)))

    def test_language_bar_lists_every_language(self):
        for path in ALL:
            text = read(path)
            folder = os.path.dirname(os.path.join(ROOT, path))
            targets = {os.path.normpath(os.path.join(folder, link)) for link in links(text)
                    if link.endswith("README.md") and "://" not in link}
            with self.subTest(readme=path):
                self.assertEqual(targets, {os.path.normpath(os.path.join(ROOT, p)) for p in ALL})

    def test_same_structure_as_english(self):
        """Mêmes sections, blocs de code et lignes de tableau : une traduction n'oublie rien."""
        reference = read(ENGLISH)
        def shape(text):
            prose = without_code(text)
            return ([level for level, _ in HEADING_RE.findall(prose)],
                    text.count("```"),
                    len(re.findall(r"^\|", prose, re.M)),
                    len(re.findall(r"^- ", prose, re.M)),
                    len(re.findall(r"^\d+\. ", prose, re.M)))
        for path in TRANSLATIONS:
            with self.subTest(readme=path):
                self.assertEqual(shape(read(path)), shape(reference))

    def test_same_code_blocks_commands(self):
        """Les commandes à copier sont identiques dans toutes les langues."""
        def commands(text):
            blocks = re.findall(r"^```(?:bash|text)\n(.*?)^```", text, re.M | re.S)
            return [b.replace("<chemin-du-plugin>", "<plugin-path>") for b in blocks]
        reference = [re.sub(r"<[^>]+>", "<x>", b) for b in commands(read(ENGLISH))]
        for path in TRANSLATIONS:
            with self.subTest(readme=path):
                self.assertEqual([re.sub(r"<[^>]+>", "<x>", b) for b in commands(read(path))], reference)

    def test_relative_links_exist(self):
        for path in ALL:
            text = read(path)
            folder = os.path.dirname(os.path.join(ROOT, path))
            for link in links(text):
                if "://" in link or link.startswith(("#", "mailto:")):
                    continue
                target = link.split("#")[0]
                with self.subTest(readme=path, lien=link):
                    self.assertTrue(os.path.exists(os.path.join(folder, target)), link)

    def test_table_of_contents_matches_headings(self):
        for path in ALL:
            prose = without_code(read(path))
            anchors = {anchor(title) for _, title in HEADING_RE.findall(prose)}
            toc = prose.split("\n## ", 2)[1]
            for target in re.findall(r"\]\(#([^)]+)\)", toc):
                with self.subTest(readme=path, ancre=target):
                    self.assertIn(target, anchors)

    def test_cross_document_anchors(self):
        """Un lien vers une section d'un autre fichier (ex. README.md#roadmap) mène à un titre."""
        for path in ALL + ["CONTRIBUTING.md"]:
            folder = os.path.dirname(os.path.join(ROOT, path))
            for link in links(read(path)):
                if "://" in link or "#" not in link or link.startswith("#"):
                    continue
                target, fragment = link.split("#", 1)
                other = os.path.relpath(os.path.join(folder, target), ROOT)
                titles = HEADING_RE.findall(without_code(read(other)))
                with self.subTest(document=path, lien=link):
                    self.assertIn(fragment, {anchor(t) for _, t in titles})


if __name__ == "__main__":
    unittest.main()
