<h1 align="center">project-forge</h1>

<p align="center">
  <strong>Uma configuração do Claude Code sob medida, justificada e segura para qualquer projeto — com a equipe de agentes certa para o seu domínio.</strong>
</p>

<p align="center">
  <strong>Idioma:</strong>
  <a href="../../README.md">English</a> |
  <a href="../fr/README.md">Français</a> |
  <a href="../es/README.md">Español</a> |
  <a href="../de/README.md">Deutsch</a> |
  <a href="../pt-BR/README.md">Português (Brasil)</a> |
  <a href="../zh-CN/README.md">简体中文</a> |
  <a href="../ja/README.md">日本語</a>
</p>

<p align="center">
  <a href="https://github.com/ElAmine01/ICP/actions/workflows/tests.yml"><img src="https://github.com/ElAmine01/ICP/actions/workflows/tests.yml/badge.svg" alt="Testes" /></a>
  <a href="https://github.com/ElAmine01/ICP/releases"><img src="https://img.shields.io/github/v/release/ElAmine01/ICP?label=release" alt="Última versão" /></a>
  <a href="../../LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="Licença MIT" /></a>
  <img src="https://img.shields.io/badge/Claude%20Code-plugin-D97757" alt="Plugin do Claude Code" />
  <img src="https://img.shields.io/badge/python-3.8%2B-3776AB?logo=python&logoColor=white" alt="Python 3.8+" />
</p>

---

## Sumário

- [Por que o project-forge](#por-que-o-project-forge)
- [Como funciona](#como-funciona)
- [Recursos](#recursos)
- [Início rápido](#início-rápido)
- [O que é gerado no seu projeto](#o-que-é-gerado-no-seu-projeto)
- [Estrutura do repositório](#estrutura-do-repositório)
- [Roteiro](#roteiro)
- [Segurança](#segurança)
- [Como contribuir](#como-contribuir)
- [Licença](#licença)

## Por que o project-forge

Configurar o Claude Code para um projeto significa se orientar entre centenas de skills, hooks, regras, agentes e servidores MCP. O project-forge faz esse trabalho por você, para **qualquer tipo de projeto**: um app web, um jogo no Roblox, um mod de Minecraft, um vídeo no Blender, um estudo de engenharia reversa…

1. **Analisa** o seu repositório (código, arquivos de configuração, histórico do git) — ou começa de um repositório vazio.
2. **Entrevista** você, apenas sobre o que a análise não encontrou.
3. **Pesquisa** o que já existe para o seu domínio (com o seu consentimento): repositórios de referência, skills, servidores MCP.
4. **Propõe um plano** em que cada item é justificado pela análise ou por uma das suas respostas, com uma **equipe de subagentes especializados** montada a partir do que o seu projeto precisa entregar.
5. **Revisa o plano** com um agente consultor que sugere melhorias: um papel que falta, uma ferramenta melhor, testes, CI…
6. **Gera** a configuração depois que você a aprova: `CLAUDE.md`, `.claude/settings.json`, regras, skills, agentes, hooks.
7. **Adapta skills externos** de catálogos que **você** escolhe, após quarentena e análise de segurança — nunca copiados como estão.
8. **Aprende** com as suas correções por meio de um arquivo de lições protegido.

Objetivo: um Claude o mais autônomo possível, **sem nunca abrir mão da segurança**, em um repositório limpo e fácil de manter. O project-forge monta o esqueleto do Claude Code do seu projeto; ele não constrói o projeto em si.

## Como funciona

```
Análise ─► Entrevista ─► Pesquisa ─► Plano + equipe ─► Consultor ─► Aprovação ─► Geração ─► Verificações ─► Skills externos
           (você)        (opcional, você) (verificado)  (você)       (você)                  (automático)    (você, peça a peça)
```

| Etapa | Quem | O que acontece |
|---|---|---|
| Análise | `analyst` (sonnet) + `explorer` (haiku) | Inventário do repositório somente leitura: stack, comandos, estrutura. |
| Entrevista | modelo principal | Só as perguntas que faltam; respostas salvas em `.claude/profile.md`. |
| Pesquisa do domínio | `researcher` (sonnet) | Web, metadados do GitHub e o índice do skills.sh. Só descoberta: nada é baixado. |
| Plano + equipe | modelo principal + `forge_tool.py team` | Grade de entregáveis (ferramenta → produtor → verificador), papéis, skills, regras, permissões. A equipe é verificada automaticamente. |
| Consultor | `advisor` (opus, somente leitura) | Até 10 sugestões de melhoria, cada uma baseada em um fato. As que você mantém alteram o plano ou viram **primeiras missões**. |
| Geração | `generator` (sonnet) | Escreve exatamente o que você aprovou. Um arquivo existente nunca é sobrescrito em silêncio. |
| Verificações | `forge_tool.py check` + `reviewer` (sonnet) | Verificações automáticas e revisão até o veredito **APROVADO**. |
| Skills externos | `scout`, `security` (opus), SkillSpector | Commit fixado, quarentena, análise, reescrita para o seu projeto, sua aprovação. |

Depois digite `/mission <tarefa>`: o Claude principal se torna o **gerente do projeto**, aciona a equipe e nunca produz nada sozinho.

## Recursos

### Uma equipe montada para o seu projeto

- **Composta para cada projeto, nunca a partir de um modelo fixo.** O `init` lista o que o projeto precisa entregar (código, dados, modelos 3D, sons, mapas, documentação…) e, para cada entregável, a ferramenta, o papel que o produz e o papel que o verifica.
- **Regras verificadas**: o modelo certo para cada tarefa (haiku para inventário, sonnet para produção e julgamento, opus para arquitetura e conteúdo hostil), ferramentas mínimas, nem `Agent` nem rede para os papéis, `Bash` restrito, verificadores nunca escrevem, pelo menos um papel que produz e um que verifica.
- **Skills pré-carregados por papel** (`conventions-projet`, `metier-<papel>`, `outils-<ferramenta>`), gerados a partir do seu projeto ou adaptados de peças externas que você escolhe.
- **Um gerente de projeto** (`/mission`): planeja, aciona e verifica de acordo com o seu critério de “pronto”, com no máximo três tentativas por tarefa.

### Hooks de segurança determinísticos

Cinco hooks `PreToolUse`, cobertos por testes automáticos em Linux, macOS e Windows:

| Hook | Bloqueia |
|---|---|
| `block-destructive` | Exclusões recursivas críticas, `sudo`, `git push --force` ou para `main`, `git reset --hard`, `git clean -f`, formatação de disco, `curl … \| sh`… |
| `protect-secrets` | Qualquer acesso a `.env*`, chaves (`*.pem`, `id_rsa*`…) e arquivos de credenciais. |
| `confine-to-project` | Qualquer escrita fora da pasta do projeto. |
| `model-router` | Um agente do plugin iniciado com um modelo diferente do seu, ou uma delegação não prevista. |
| `fetch-allowlist` | Qualquer acesso à web de um agente do plugin fora da sua lista permitida; buscas que parecem um segredo. |

### Skills externos, nunca copiados às cegas

- Somente de catálogos que **você** escolhe; o [ECC](https://github.com/affaan-m/ECC) (MIT) é sugerido, já marcado, para projetos de software, com um **kit inicial** verificado.
- Commit fixado por `git ls-remote`, impressões digitais SHA-256, quarentena, o scanner do project-forge e o [SkillSpector](https://github.com/NVIDIA/SkillSpector) (análises estática e por LLM), depois o agente `security` (opus).
- Cada peça — skill, agente, regra ou método de trabalho — é **reescrita** para o seu projeto, revisada e registrada em `forge.lock.json` com a sua procedência.

### Memória e auditoria

- **`.claude/lessons.md`**: apenas lições das suas correções e de falhas observadas, gravadas por uma única porta (`forge_lessons.py`) com a sua aprovação.
- **`/project-forge:audit`**: relê a configuração, as lições e o registro de ações sensíveis e propõe correções uma a uma.

## Início rápido

Requisitos: um Claude Code recente, `git`, Python 3.8+ e `bash` (Linux, macOS, ou Git Bash / WSL no Windows).

```bash
git clone https://github.com/ElAmine01/ICP.git project-forge
claude --plugin-dir ./project-forge
```

Depois, dentro do projeto que você quer configurar:

```text
/project-forge:init
```

Opcional, para skills externos: instale o [SkillSpector](https://github.com/NVIDIA/SkillSpector), por exemplo com `uv tool install --python 3.13 git+https://github.com/NVIDIA/skillspector.git`. Sem ele, todo o resto funciona e nenhum skill externo é adicionado.

Valide o manifesto e rode os testes:

```bash
claude plugin validate ./project-forge
bash project-forge/tests/run.sh
```

> A publicação em um marketplace virá com a primeira versão pública.

## O que é gerado no seu projeto

Somente o que o plano aprovado contém, cada arquivo com a sua origem:

```
CLAUDE.md                 # comandos, convenções, equipe, primeiras missões
.claude/settings.json     # permissões por nível de ação
.claude/rules/
.claude/skills/           # skills dos papéis, /mission
.claude/agents/           # um agente por papel
.claude/hooks/            # cópia opcional dos hooks de segurança
.claude/profile.md        # respostas da entrevista
.claude/lessons.md        # lições aprendidas
.claude/forge.lock.json   # o que foi instalado: procedência + impressão digital
```

Verifique uma configuração a qualquer momento:

```bash
python3 <caminho-do-plugin>/scripts/forge_tool.py check --project .
```

## Estrutura do repositório

```
project-forge/
├── .claude-plugin/plugin.json   # manifesto
├── skills/                      # init, interview, generate, research, audit
├── agents/                      # analyst, explorer, generator, scout, researcher,
│                                # security, reviewer, advisor
├── hooks/                       # hooks.json, cinco hooks, lib/ (lógica em Python)
├── scripts/                     # forge_tool.py, forge_quarantine.py, forge_lessons.py
├── registry/allowlist.json      # fontes permitidas, catálogos sugeridos, kit inicial
├── tests/                       # testes automáticos (GitHub Actions)
└── docs/                        # READMEs traduzidos
```

Os documentos de design — [VISION.md](../../VISION.md), [SECURITY.md](../../SECURITY.md), [CHANGELOG.md](../../CHANGELOG.md) — estão escritos em francês.

## Roteiro

| Versão | Conteúdo | Status |
|---|---|---|
| v0.1 | Hooks de segurança, testes, CI | ✅ publicada |
| v0.2 | `init` e `interview`, `analyst` e `explorer`, `model-router` | ✅ publicada |
| v0.3 | `generator`: skills, regras e agentes sob medida | ✅ publicada |
| v0.4 | Skills externos: `research`, `scout`, `security`, SkillSpector, adaptação | ✅ publicada |
| v0.5 | Memória protegida, registro de ações sensíveis, `audit` | ✅ publicada |
| v0.6 | Equipe do projeto: pesquisa do domínio, skills por papel, `/mission`, níveis de autonomia, kit inicial do ECC | ✅ publicada (0.6.0) |
| não publicada | Equipe composta para cada projeto, grade de entregáveis, agente consultor, busca no skills.sh | ✅ na `main` |
| v0.7 | Servidores MCP verificados e atribuídos por papel, zona de conteúdo hostil | 🚧 próxima |

## Segurança

Os hooks reduzem muito os riscos, mas não garantem tudo: nenhum sistema impede totalmente a injeção de prompt. O que é protegido, o que não é e como relatar uma vulnerabilidade: [SECURITY.md](../../SECURITY.md).

## Como contribuir

Contribuições são bem-vindas. Leia o [CONTRIBUTING.md](../../CONTRIBUTING.md) (em inglês) e siga o [código de conduta](../../CODE_OF_CONDUCT.md).

## Licença

[MIT](../../LICENSE)
