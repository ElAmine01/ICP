# .forge-build — sources à indentation explicite

Certains fichiers Python du plugin sont écrits ici dans un format où **chaque ligne commence par son niveau d'indentation** (`0|`, `1|`, `2|`… ; un niveau = 4 espaces). Ce format résiste aux outils qui abîment les espaces en début de ligne (copier-coller, certaines interfaces de chat ou d'édition).

| Source | Fichier généré |
|---|---|
| `forge_common.src` | `hooks/lib/forge_common.py` |
| `test_build.src` | `tests/test_build.py` |
| `model_router.src` | `hooks/lib/model_router.py` |
| `test_model_router.src` | `tests/test_model_router.py` |
| `test_components.src` | `tests/test_components.py` |
| `forge_tool.src` | `scripts/forge_tool.py` |
| `test_forge_tool.src` | `tests/test_forge_tool.py` |
| `forge_quarantine.src` | `scripts/forge_quarantine.py` |
| `test_forge_quarantine.src` | `tests/test_forge_quarantine.py` |
| `fetch_allowlist.src` | `hooks/lib/fetch_allowlist.py` |
| `test_fetch_allowlist.src` | `tests/test_fetch_allowlist.py` |
| `test_journal.src` | `tests/test_journal.py` |
| `confine_to_project.src` | `hooks/lib/confine_to_project.py` |
| `test_hooks.src` | `tests/test_hooks.py` |
| `forge_lessons.src` | `scripts/forge_lessons.py` |
| `test_forge_lessons.src` | `tests/test_forge_lessons.py` |

## Régénérer

```bash
python .forge-build/indent.py .forge-build/forge_common.src hooks/lib/forge_common.py
```

## Règles

- Modifier **la source**, puis régénérer : ne pas éditer le fichier généré à la main.
- Committer la source et le fichier généré ensemble.
- Le test `tests/test_build.py` (lancé par `bash tests/run.sh` et la CI) échoue si le fichier généré ne correspond plus à sa source.
