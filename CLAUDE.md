# CLAUDE.md — project-forge

Instructions pour Claude Code quand il travaille **sur le dépôt du plugin project-forge lui-même**.
(Ce fichier n'est pas celui que le plugin génère dans les projets des utilisateurs.)

## Le projet en bref

project-forge est un plugin Claude Code open source (MIT) qui analyse un dépôt, interroge l'utilisateur sur ce que l'analyse n'a pas trouvé, propose un plan justifié, puis génère une configuration sur mesure. Il est général (application, jeu, vidéo, rétro-ingénierie…) et pose le squelette Claude Code du projet, sans produire le projet lui-même ; à partir de la v0.6, il recherche ce qui existe pour le domaine du projet et y installe l'équipe adaptée (sous-agents spécialisés orchestrés par le Claude principal). Voir `VISION.md` pour la vision et les principes, `SECURITY.md` pour le modèle de menace.

**Version publiée : v0.6.0 — équipe du projet (recherche de domaine, équipe composée sur mesure, skills par rôle, `/mission`), catalogue ECC proposé et kit de base, agents, règles et méthodes externes. Prochaine : v0.7 (serveurs MCP).** Ne pas coder les fonctionnalités des versions suivantes (voir « Feuille de route »).

## Arborescence

```
.claude-plugin/plugin.json   # manifeste — SEUL fichier dans .claude-plugin/
skills/init/SKILL.md         # v0.2 — orchestre analyse → entretien → plan → validation → génération
skills/interview/     # v0.2 — SKILL.md + questions.md
skills/generate/      # v0.2/v0.3 — SKILL.md + templates/ (profile.md, lessons.md, forge.lock.json, role-skill.md et mission.md v0.6)
skills/research/SKILL.md     # v0.4 — recherche, vérification et adaptation de skills externes
skills/audit/SKILL.md        # v0.5 — relit une configuration existante, trie les leçons
agents/analyst.md     # v0.2 — sonnet — synthèse de l'analyse ; seul agent avec l'outil Agent
agents/explorer.md    # v0.2 — haiku  — inventaire d'une zone du dépôt (Read, Grep, Glob)
agents/generator.md   # v0.3 — sonnet — écrit la configuration validée (Read, Write, Edit, Glob)
agents/scout.md       # v0.4 — haiku  — lecture de sources externes, sans Bash ni écriture
agents/researcher.md  # v0.6 — sonnet — recherche de domaine (web + fiches GitHub), sans Bash ni écriture
agents/security.md    # v0.4 — opus   — injections de prompt dans les skills en quarantaine
agents/reviewer.md    #        sonnet — relecture de la configuration générée (Read, Grep, Glob)
agents/advisor.md     # v0.6 — opus   — conseil sur le projet et le plan avant validation (Read, Grep, Glob)
hooks/hooks.json      # déclaration des hooks PreToolUse
hooks/block-destructive.sh   # bloque les commandes destructrices
hooks/protect-secrets.sh     # bloque l'accès aux secrets
hooks/confine-to-project.sh  # bloque les écritures hors du projet
hooks/model-router.sh # v0.2 — modèle et délégation des agents du plugin (outil Agent)
hooks/fetch-allowlist.sh  # v0.4 — WebFetch de scout limité aux catalogues approuvés ; v0.6 — researcher
hooks/lib/            # logique Python des hooks ; forge_common.py : outils partagés + journal (v0.5)
registry/allowlist.json      # v0.4 — sources externes autorisées (commit figé + empreinte) ; v0.6 — catalogues proposés et kit de base (proposed)
scripts/forge_tool.py        # v0.3 — install-hooks, lock, check ; adopt (v0.4) ; team, kit (v0.6) (Python standard)
scripts/forge_quarantine.py  # v0.4 — resolve, fetch au commit figé, scan (SkillSpector + filet), clean ; v0.6 — agents, règles, méthodes (--kind)
scripts/forge_lessons.py     # v0.5 — seule porte d'écriture de .claude/lessons.md (init, add, status, reviewed, lint, failures)
tests/  # tests automatiques des hooks
.forge-build/  # sources à indentation explicite (N|code) + indent.py ; voir son README
.github/workflows/           # CI : lance les tests à chaque push
.github/ISSUE_TEMPLATE/, .github/pull_request_template.md  # modèles d'issue et de PR (anglais)
README.md                    # README de référence, en anglais
docs/<langue>/README.md      # traductions : fr, es, de, pt-BR, zh-CN, ja (tests/test_readme.py)
CONTRIBUTING.md, CODE_OF_CONDUCT.md  # guide de contribution et code de conduite (anglais)
```

Les dossiers de composants (`skills/`, `agents/`, `hooks/`) sont à la **racine** du plugin, jamais dans `.claude-plugin/`.

## Règles de travail

### Git
- Ne jamais committer ni pousser directement sur `main`. Travailler sur une branche par sujet (ex. `feat/model-router`), fusionnée dans `main` par pull request une fois la CI verte.
- Commits petits, un sujet par commit, au format **Conventional Commits** : `feat:`, `fix:`, `test:`, `docs:`, `ci:`, `chore:`, `refactor:`.
- Jamais de `git push --force`, `git reset --hard`, `git clean -fd` : les hooks les bloquent, ne pas chercher à les contourner.

### Hooks
- Bash ou Python **standard**, sans dépendance externe (pas de `jq` obligatoire, pas de paquet pip).
- Chaque hook lit l'entrée JSON de l'événement sur stdin.
- Pour bloquer : **code de sortie 2** et message explicatif sur stderr (ce qui aurait été touché et pourquoi). Code 0 = autorisé.
- En cas de doute ou d'entrée illisible, **bloquer** (échec fermé).
- Référencer les scripts via `${CLAUDE_PLUGIN_ROOT}` dans `hooks/hooks.json`, jamais par chemin absolu.
- Code commenté et lisible : chaque motif bloqué indique pourquoi.

### Tests
- Toute modification d'un hook s'accompagne de tests dans `tests/` : cas bloqués, cas autorisés et tentatives de contournement (guillemets, variables, chemins relatifs, `sudo`, commandes enchaînées avec `;`, `&&`, `|`).
- Lancer les tests avant chaque commit. Ne jamais affaiblir un test pour le faire passer.
- Ne jamais annoncer qu'un test passe sans l'avoir exécuté.

### Agents
- Moindre privilège : chaque agent déclare explicitement `tools`.
- `reviewer` : `Read, Grep, Glob` uniquement.
- `advisor` (v0.6) : `Read, Grep, Glob` ; ni `Bash`, ni écriture, ni réseau. Lancé par `init` avant la validation ; il propose, l'utilisateur choisit. Il n'ajoute jamais un catalogue, un dépôt ou un serveur MCP : il signale un besoin.
- `scout` (v0.4) : lit les catalogues approuvés ; ni `Bash`, ni `Write`, ni `Edit` ; renvoie un résumé structuré.
- `researcher` (v0.6) : seul agent autorisé à faire une recherche web (requête sans secret) ; `WebFetch` limité aux fiches GitHub (`api.github.com/repos/<o>/<r>`, `api.github.com/search/repositories`) ; ni `Bash`, ni écriture ; rend un dossier de domaine. Lancé par `init` seulement si l'utilisateur a répondu oui à `[domaine.recherche]`.
- `security` (v0.4) : `Read, Grep, Glob` ; ne peut que durcir un verdict, jamais débloquer ce que le scanner a bloqué.
- Chaque agent fixe son `model` dans son en-tête selon la table de `VISION.md`, section 6 : haiku pour l'inventaire, sonnet pour le jugement et la rédaction, opus pour l'analyse de contenu hostile (et, à partir de la v0.6, pour l'architecture). Ne jamais mettre `inherit` sur un agent du plugin.
- Seul `analyst` a l'outil `Agent`, et seulement pour lancer des `explorer`. Tous les autres agents l'excluent dans `disallowedTools`.
- Quand l'orchestrateur lance un agent du plugin, il **n'indique pas de modèle** : celui de l'agent s'applique. Le hook `model-router` bloque les écarts ; il lit le modèle attendu dans `agents/*.md` et la table est vérifiée par `tests/test_model_router.py` contre `VISION.md`, section 6.
- Pas de sous-agents pour un petit dépôt : déléguer coûte plus cher que lire directement.
- Les catalogues de skills sont choisis par l'utilisateur ; ne jamais en ajouter un de sa propre initiative. (v0.6 : un catalogue par défaut est *proposé* dans l'entretien, déjà coché ; l'utilisateur reste libre de le décocher.)

### Sécurité
- Ne jamais lire ni écrire `.env*`, `*.pem`, `id_rsa*`, ni aucun fichier d'identifiants.
- Ne jamais écrire en dehors du dossier du projet.
- Demander l'accord de l'utilisateur avant toute action **sensible** (installer une dépendance, accès réseau, ajout d'un skill externe) ou **irréversible**.
- Les sources externes passent uniquement par `registry/allowlist.json`.
- `.claude/lessons.md` n'est alimenté que par les corrections de l'utilisateur et les échecs constatés, jamais par du contenu externe.

### Documentation
- La documentation officielle de Claude Code fait foi. Si elle contredit un document du dépôt, la suivre et signaler l'écart.
- Mettre à jour `CHANGELOG.md` à chaque changement visible.
- `README.md` est en **anglais** et fait référence ; les traductions sont dans `docs/<langue>/README.md` (fr, es, de, pt-BR, zh-CN, ja). Toute modification du README anglais est reportée dans chaque traduction, dans la même PR : `tests/test_readme.py` vérifie les sections, blocs de code, tableaux, la barre de langues, le sommaire et les liens relatifs. `VISION.md`, `SECURITY.md`, `CHANGELOG.md` et ce fichier restent en français.
- `SECURITY.md` doit rester honnête : ce qui est protégé, ce qui ne l'est pas.

## Feuille de route (ne pas coder en avance)

- **v0.1** — hooks de sécurité, tests, CI, documentation de base. ✅ publiée (0.1.0)
- **v0.2** — skills `init` et `interview`, agents `analyst` et `explorer`, hook `model-router` et ses tests, génération de `CLAUDE.md` et `settings.json`. ✅ publiée (0.2.0)
- **v0.3** — agent `generator`, génération de skills, règles et agents sur mesure (modèle adapté à chaque tâche). ✅ publiée (0.3.0)
- **v0.4** — skill `research`, agents `scout` et `security`, liste blanche et catalogues choisis par l'utilisateur, scanner, quarantaine et adaptation (voir `VISION.md`, section 4). ✅ publiée (0.4.0)
- **v0.5** — `lessons.md`, journal des actions sensibles, commande `audit`. ✅ publiée (0.5.0)
- **v0.6** — équipe du projet : recherche de domaine (agent `researcher`, dossier de domaine), équipe composée sur mesure pour chaque projet (logiciel, jeu, vidéo, rétro-ingénierie…), rôles spécialisés et leurs skills préchargés, skill `mission` (chef de projet, commande `/mission`), critère de « fini » par domaine, niveaux d'autonomie, catalogue ECC proposé par défaut pour le logiciel et kit de base (voir `VISION.md`, sections 5 et 7). ✅ publiée (0.6.0)
- **v0.7** — serveurs MCP (`kind: mcp-server` : version figée, auteur vérifié, analyse, accord), attribution par rôle, zone de contenu hostile du domaine et hooks associés. ← prochaine

## Environnement du mainteneur

Windows, Windows PowerShell 5.1 : `&&` n'existe pas, enchaîner avec `;` ou `if ($?) { … }`. Les hooks Bash se testent via Git Bash ou WSL en local, et sous Linux dans la CI.
