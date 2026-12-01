# Changelog

Toutes les évolutions notables de project-forge sont consignées ici.

Le format suit [Keep a Changelog](https://keepachangelog.com/fr/1.1.0/) et le projet respecte le [versionnage sémantique](https://semver.org/lang/fr/). Les messages de commit suivent [Conventional Commits](https://www.conventionalcommits.org/fr/).

## [Non publié]

Objectif : **v0.1.0 — le socle de sécurité**, sur la branche `init/v0.1`.

### Ajouté

- Manifeste du plugin `.claude-plugin/plugin.json` (nom `project-forge`, version `0.1.0`, licence MIT).
- Déclaration des hooks `PreToolUse` dans `hooks/hooks.json` : `block-destructive`, `protect-secrets`, `confine-to-project` (blocage par code de sortie 2).
- `.claude/settings.json` pour le développement du plugin : permissions `allow` / `ask` / `deny` alignées sur les quatre niveaux d'action, et hooks de sécurité.
- Orchestration par modèle : chaque agent fixe son `model` selon sa tâche (haiku pour l'inventaire, sonnet pour le jugement et la rédaction, opus pour le contenu hostile). Seul `analyst` peut lancer d'autres agents. Voir `VISION.md`, section 6.
- Agent `reviewer` (`agents/reviewer.md`, sonnet) : relecture en lecture seule (`Read`, `Grep`, `Glob`) des configurations générées, avec verdict APPROUVÉ / À CORRIGER / REFUSÉ.
- Agent `analyst` (`agents/analyst.md`, sonnet) : squelette et spécification v0.2 ; synthèse de l'analyse, lance des `explorer` sur les gros dépôts.
- Agent `explorer` (`agents/explorer.md`, haiku) : squelette et spécification v0.2 ; inventaire factuel d'une zone du dépôt, sans outil `Agent`.
- Agent `generator` (`agents/generator.md`, sonnet) : squelette et spécification v0.3 ; écrit uniquement ce que le plan validé prévoit, sans `Bash` ni réseau.
- Agent `scout` (`agents/scout.md`, haiku) : squelette et spécification v0.4 (`WebFetch`, `Read` ; ni `Bash` ni écriture), avec deux modes : catalogue (métadonnées seulement) et entrée figée.
- Agent `security` (`agents/security.md`, opus) : squelette et spécification v0.4 ; analyse en lecture seule des skills externes en quarantaine ; ne peut que durcir le verdict.
- Skill `init` (`skills/init/SKILL.md`) : squelette, inactif en v0.1 ; documente le déroulé analyse → entretien → plan → validation → génération.
- Skill `research` (`skills/research/SKILL.md`) : squelette et spécification v0.4 ; recherche dans les catalogues choisis par l'utilisateur, classement (adéquation avant popularité), quarantaine, scanner, `security`, adaptation, `reviewer`.
- `registry/allowlist.json` : livré vide, avec sections `catalogs` et `entries`, politique et schéma documentés.
- Banque de questions de l'entretien `skills/interview/questions.md`, dont `[projet.type]` et `[skills.catalogues]`.
- Modèles de génération dans `skills/generate/templates/` : `profile.md` (réponses de l'entretien), `lessons.md` (mémoire protégée) et `forge.lock.json` (provenance, empreinte de l'original et de la version adaptée, verdicts).
- Documentation : `VISION.md` (dont le déroulé de recherche de skills et l'adaptation par type de projet), `README.md`, `CLAUDE.md`, `SECURITY.md`, `CHANGELOG.md`.
- Hook `block-destructive` (`hooks/block-destructive.sh`, logique dans `hooks/lib/block_destructive.py`) : bloque l'élévation de privilèges (`sudo`, `doas`, `su`…), les suppressions récursives de la racine du disque, du dossier personnel, de la racine du projet, de ses parents, de `.git` ou d'une cible indéterminable (`rm -r`, `Remove-Item -Recurse`, `rd /s`, `find -delete` sans filtre), les `chmod`/`chown -R` hors d'un sous-dossier du projet, les opérations git irréversibles (push forcé ou vers `main`/`master`, suppression distante, `reset --hard`, `clean -f`, `branch -D`, `checkout`/`restore` de fichiers, `stash clear`/`drop`, réécriture d'historique), le formatage et l'écriture brute sur un disque, l'arrêt de la machine, `curl … | sh` et la bombe fork.
- Hook `protect-secrets` (`hooks/protect-secrets.sh`, logique dans `hooks/lib/protect_secrets.py`) : bloque l'accès aux `.env*` (sauf modèles `.env.example`, `.env.sample`, `.env.template`, `.env.dist`), aux clés et certificats privés, aux clés SSH privées, aux fichiers d'identifiants et aux dossiers `.ssh`, `.gnupg`, `.aws` — via `Read`, `Edit`, `Write`, `MultiEdit`, `NotebookEdit`, `Grep` et les commandes shell (jokers développés, liens symboliques résolus).
- Hook `confine-to-project` (`hooks/confine-to-project.sh`, logique dans `hooks/lib/confine_to_project.py`) : bloque les écritures, suppressions et déplacements hors du projet (dossiers temporaires tolérés), les écritures directes dans `.git/`, les installations globales (`npm -g`, `pip --user`), `git config --global` en écriture et toute cible indéterminable.
- Lanceur commun `hooks/lib/launcher.sh` : trouve Python 3.8+ et convertit tout échec en code 2 (échec fermé).
- Tests `tests/test_hooks.py` (lancés par `bash tests/run.sh`) : cas bloqués, cas autorisés et contournements pour chaque hook, échec fermé sur entrée illisible, tests de bout en bout des scripts `.sh` et cohérence de `hooks/hooks.json` / `.claude/settings.json`.
- CI `.github/workflows/tests.yml` : JSON, syntaxe Bash et ShellCheck, puis tests sous Linux (Python 3.8 et 3.13), macOS et Windows (Git Bash).
- Squelettes des skills `interview` (v0.2), `generate` (v0.2/v0.3) et `audit` (v0.5) : inactifs en v0.1, ils documentent le comportement prévu.
- `LICENSE` (MIT) et `.gitignore`.

### Modifié

- Les hooks surveillent aussi l'outil `PowerShell` de Claude Code (`hooks/hooks.json` et `.claude/settings.json`), que leur logique savait déjà analyser.
- `SECURITY.md` décrit précisément ce que bloque chaque hook et ses limites (interpréteurs, recherches récursives, variables d'environnement, écritures faites par un programme, modèles `.env.*`).
- CI : `actions/checkout` et `actions/setup-python` passent en v7 (fin de Node 20).

### À faire avant la publication de 0.1.0

- [x] Scripts `hooks/block-destructive.sh`, `hooks/protect-secrets.sh`, `hooks/confine-to-project.sh`.
- [x] Tests automatiques des hooks dans `tests/` (cas bloqués, cas autorisés, contournements).
- [x] Workflow GitHub Actions dans `.github/workflows/` (à confirmer au premier push).
- [x] `LICENSE` (MIT), `.gitignore` (dont `.claude/forge-quarantine/` et `.claude/settings.local.json`).
- [x] Squelettes restants : `skills/interview/SKILL.md`, `skills/generate/SKILL.md`, `skills/audit/SKILL.md`.
- [x] Initialisation du dépôt git et branche `init/v0.1`.
- [x] `SECURITY.md` à jour : ce que les hooks protègent et leurs limites.
- [ ] Essai réel du plugin dans Claude Code (blocage observé en session).

### Sécurité

- Les trois scripts de hooks existent désormais : les hooks déclarés bloquent réellement (code 2). Python 3.8+ est requis ; s'il est absent, toute action contrôlée est bloquée.
- Limites connues des hooks (heuristiques) : le code exécuté par un interpréteur (`python -c`, `node -e`, scripts) n'est pas analysé ; les alias git et les fonctions shell ne sont pas résolus ; un `grep -r` ou un `Grep` sur un dossier entier peut lire un `.env` sans le nommer ; l'affichage des variables d'environnement (`env`, `printenv`) n'est pas bloqué.
- Limite connue : jusqu'au hook `model-router` (v0.2), le modèle fixé dans chaque agent peut être remplacé par l'orchestrateur, et un sous-agent qui a l'outil `Agent` peut lancer n'importe quel type d'agent.

## Feuille de route

- **0.2.0** — skills `init` et `interview`, agents `analyst` et `explorer`, hook `model-router` et ses tests, génération de `CLAUDE.md` et `settings.json`.
- **0.3.0** — agent `generator`, génération de skills, de règles et d'agents sur mesure (modèle adapté à chaque tâche).
- **0.4.0** — skill `research`, agents `scout` et `security`, liste blanche et catalogues choisis par l'utilisateur, scanner déterministe (ou intégration d'un scanner existant), quarantaine et adaptation.
- **0.5.0** — `lessons.md`, journal des actions sensibles, commande `audit`.

[Non publié]: https://github.com/ElAmine01/ICP/commits/init/v0.1
