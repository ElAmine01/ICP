<h1 align="center">project-forge</h1>

<p align="center">
  <strong>为任何项目量身打造、有理有据且安全的 Claude Code 配置，并配备适合其领域的智能体团队。</strong>
</p>

<p align="center">
  <strong>语言：</strong>
  <a href="../../README.md">English</a> |
  <a href="../fr/README.md">Français</a> |
  <a href="../es/README.md">Español</a> |
  <a href="../de/README.md">Deutsch</a> |
  <a href="../pt-BR/README.md">Português (Brasil)</a> |
  <a href="../zh-CN/README.md">简体中文</a> |
  <a href="../ja/README.md">日本語</a>
</p>

<p align="center">
  <a href="https://github.com/ElAmine01/ICP/actions/workflows/tests.yml"><img src="https://github.com/ElAmine01/ICP/actions/workflows/tests.yml/badge.svg" alt="测试" /></a>
  <a href="https://github.com/ElAmine01/ICP/releases"><img src="https://img.shields.io/github/v/release/ElAmine01/ICP?label=release" alt="最新版本" /></a>
  <a href="../../LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="MIT 许可证" /></a>
  <img src="https://img.shields.io/badge/Claude%20Code-plugin-D97757" alt="Claude Code 插件" />
  <img src="https://img.shields.io/badge/python-3.8%2B-3776AB?logo=python&logoColor=white" alt="Python 3.8+" />
</p>

---

## 目录

- [为什么选择 project-forge](#为什么选择-project-forge)
- [工作流程](#工作流程)
- [功能](#功能)
- [快速开始](#快速开始)
- [在你的项目中生成的内容](#在你的项目中生成的内容)
- [仓库结构](#仓库结构)
- [路线图](#路线图)
- [安全](#安全)
- [参与贡献](#参与贡献)
- [许可证](#许可证)

## 为什么选择 project-forge

为一个项目配置 Claude Code，意味着要在数百个 skill、hook、规则、智能体和 MCP 服务器之间找到方向。project-forge 替你完成这项工作，适用于**任何类型的项目**：Web 应用、Roblox 游戏、Minecraft 模组、Blender 视频、逆向工程研究……

1. **分析**你的仓库（代码、配置文件、git 历史），也可以从空仓库开始。
2. **访谈**你，只询问分析未能找到的内容。
3. **调研**你所在领域已有的资源（需经你同意）：参考仓库、skill、MCP 服务器。
4. **提出计划**，其中每一项都有分析结果或你的回答作为依据，并根据项目需要交付的成果组建一支**专业子智能体团队**。
5. **审阅计划**：由顾问智能体提出改进建议，例如缺少的角色、更合适的工具、测试、CI……
6. 在你批准后**生成**配置：`CLAUDE.md`、`.claude/settings.json`、规则、skill、智能体、hook。
7. **改编外部 skill**：只来自**你**选择的目录，经过隔离和安全分析，绝不原样复制。
8. 通过受保护的经验文件，从你的纠正中**学习**。

目标：让 Claude 尽可能自主地工作，**绝不以牺牲安全为代价**，并保持仓库整洁、易于维护。project-forge 只为你的项目搭建 Claude Code 骨架，不会替你完成项目本身。

## 工作流程

```
分析 ─► 访谈 ─► 领域调研 ─► 计划 + 团队 ─► 顾问 ─► 批准 ─► 生成 ─► 检查 ─► 外部 skill
        (你)    (可选，你)   (已校验)        (你)    (你)            (自动)  (你，逐项确认)
```

| 步骤 | 执行者 | 内容 |
|---|---|---|
| 分析 | `analyst`（sonnet）+ `explorer`（haiku） | 只读盘点仓库：技术栈、命令、结构。 |
| 访谈 | 主模型 | 只问缺少的问题；回答保存在 `.claude/profile.md`。 |
| 领域调研 | `researcher`（sonnet） | 网页、GitHub 元数据和 skills.sh 索引。仅做发现，不下载任何内容。 |
| 计划 + 团队 | 主模型 + `forge_tool.py team` | 交付物表（工具 → 产出者 → 校验者）、角色、skill、规则、权限。团队由程序自动校验。 |
| 顾问 | `advisor`（opus，只读） | 最多 10 条改进建议，每条都有事实依据。你采纳的建议会修改计划，或成为**首批任务**。 |
| 生成 | `generator`（sonnet） | 严格按你批准的内容写入。绝不悄悄覆盖已有文件。 |
| 检查 | `forge_tool.py check` + `reviewer`（sonnet） | 程序化检查，然后审阅，直到结论为**通过**。 |
| 外部 skill | `scout`、`security`（opus）、SkillSpector | 固定提交、隔离、分析、针对你的项目重写，并征得你的同意。 |

之后输入 `/mission <任务>`：主 Claude 成为**项目负责人**，调度团队，自己从不直接产出。

## 功能

### 为你的项目组建的团队

- **按项目组建，从不套用固定模板。** `init` 先列出项目需要交付的成果（代码、数据、3D 模型、音效、地图、文档……），并为每项成果确定工具、负责产出的角色和负责校验的角色。
- **经过校验的规则**：每项任务使用合适的模型（haiku 负责盘点，sonnet 负责产出和判断，opus 负责架构和不可信内容），工具最小化，角色既无 `Agent` 也无网络访问，`Bash` 受限，校验者从不写入，至少有一个产出角色和一个校验角色。
- **按角色预加载的 skill**（`conventions-projet`、`metier-<角色>`、`outils-<工具>`），根据你的项目生成，或由你选择的外部组件改编而来。
- **项目负责人**（`/mission`）：按照你对“完成”的定义进行规划、调度和校验，每项任务最多尝试三次。

### 确定性的安全 hook

五个 `PreToolUse` hook，均有在 Linux、macOS 和 Windows 上运行的自动化测试：

| Hook | 拦截内容 |
|---|---|
| `block-destructive` | 危险的递归删除、`sudo`、`git push --force` 或推送到 `main`、`git reset --hard`、`git clean -f`、磁盘格式化、`curl … \| sh`…… |
| `protect-secrets` | 对 `.env*`、密钥（`*.pem`、`id_rsa*`……）和凭据文件的任何访问。 |
| `confine-to-project` | 对项目文件夹之外的任何写入。 |
| `model-router` | 以非预设模型启动的插件智能体，或未经规划的委派。 |
| `fetch-allowlist` | 插件智能体在允许列表之外的任何网络访问；看起来像密钥的搜索请求。 |

### 外部 skill，绝不盲目复制

- 只来自**你**选择的目录；对软件项目会默认勾选推荐 [ECC](https://github.com/affaan-m/ECC)（MIT），并附带经过校验的**基础套件**。
- 通过 `git ls-remote` 固定提交，计算 SHA-256 指纹，隔离存放，经过 project-forge 自带扫描器和 [SkillSpector](https://github.com/NVIDIA/SkillSpector)（静态与 LLM 两轮）检查，再由 `security` 智能体（opus）审查。
- 每个组件（skill、智能体、规则或工作方法）都会针对你的项目**重写**、经过审阅，并连同来源记录在 `forge.lock.json` 中。

### 记忆与审计

- **`.claude/lessons.md`**：只记录来自你的纠正和已确认失败的经验，通过唯一入口（`forge_lessons.py`）在你同意后写入。
- **`/project-forge:audit`**：重新检查配置、经验和敏感操作日志，然后逐条提出修正建议。

## 快速开始

要求：较新版本的 Claude Code、`git`、Python 3.8+ 以及 `bash`（Linux、macOS，或 Windows 上的 Git Bash / WSL）。

```bash
git clone https://github.com/ElAmine01/ICP.git project-forge
claude --plugin-dir ./project-forge
```

然后在要配置的项目中运行：

```text
/project-forge:init
```

可选（用于外部 skill）：安装 [SkillSpector](https://github.com/NVIDIA/SkillSpector)，例如 `uv tool install --python 3.13 git+https://github.com/NVIDIA/skillspector.git`。没有它，其余功能照常可用，只是不会添加外部 skill。

校验清单并运行测试：

```bash
claude plugin validate ./project-forge
bash project-forge/tests/run.sh
```

> 首个公开版本发布时将上架插件市场。

## 在你的项目中生成的内容

只生成已批准计划中的内容，每个文件都注明来源：

```
CLAUDE.md                 # 命令、约定、团队、首批任务
.claude/settings.json     # 按操作级别设置的权限
.claude/rules/
.claude/skills/           # 角色 skill、/mission
.claude/agents/           # 每个角色一个智能体
.claude/hooks/            # 安全 hook 的可选副本
.claude/profile.md        # 访谈回答
.claude/lessons.md        # 经验记录
.claude/forge.lock.json   # 已安装内容：来源 + 指纹
```

随时检查配置：

```bash
python3 <插件路径>/scripts/forge_tool.py check --project .
```

## 仓库结构

```
project-forge/
├── .claude-plugin/plugin.json   # 清单
├── skills/                      # init、interview、generate、research、audit
├── agents/                      # analyst、explorer、generator、scout、researcher、
│                                # security、reviewer、advisor
├── hooks/                       # hooks.json、五个 hook、lib/（Python 逻辑）
├── scripts/                     # forge_tool.py、forge_quarantine.py、forge_lessons.py
├── registry/allowlist.json      # 允许的来源、推荐目录、基础套件
├── tests/                       # 自动化测试（GitHub Actions）
└── docs/                        # 各语言 README
```

设计文档 [VISION.md](../../VISION.md)、[SECURITY.md](../../SECURITY.md)、[CHANGELOG.md](../../CHANGELOG.md) 使用法语撰写。

## 路线图

| 版本 | 内容 | 状态 |
|---|---|---|
| v0.1 | 安全 hook、测试、CI | ✅ 已发布 |
| v0.2 | `init` 和 `interview`，`analyst` 和 `explorer`，`model-router` | ✅ 已发布 |
| v0.3 | `generator`：量身定制的 skill、规则和智能体 | ✅ 已发布 |
| v0.4 | 外部 skill：`research`、`scout`、`security`、SkillSpector、改编 | ✅ 已发布 |
| v0.5 | 受保护的记忆、敏感操作日志、`audit` | ✅ 已发布 |
| v0.6 | 项目团队：领域调研、按角色的 skill、`/mission`、自主级别、ECC 基础套件 | ✅ 已发布（0.6.0） |
| 未发布 | 按项目组建团队、交付物表、顾问智能体、skills.sh 搜索 | ✅ 已在 `main` |
| v0.7 | 经过校验并按角色分配的 MCP 服务器，不可信内容隔离区 | 🚧 下一版 |

## 安全

hook 能大幅降低风险，但无法保证一切：没有任何系统能完全防止提示注入。哪些受到保护、哪些没有，以及如何报告漏洞，请见 [SECURITY.md](../../SECURITY.md)。

## 参与贡献

欢迎贡献。请阅读 [CONTRIBUTING.md](../../CONTRIBUTING.md)（英文），并遵守[行为准则](../../CODE_OF_CONDUCT.md)。

## 许可证

[MIT](../../LICENSE)
