<h1 align="center">project-forge</h1>

<p align="center">
  <strong>どんなプロジェクトにも、根拠があり安全な、オーダーメイドの Claude Code 設定を。そのドメインに合ったエージェントチームとともに。</strong>
</p>

<p align="center">
  <strong>言語：</strong>
  <a href="../../README.md">English</a> |
  <a href="../fr/README.md">Français</a> |
  <a href="../es/README.md">Español</a> |
  <a href="../de/README.md">Deutsch</a> |
  <a href="../pt-BR/README.md">Português (Brasil)</a> |
  <a href="../zh-CN/README.md">简体中文</a> |
  <a href="../ja/README.md">日本語</a>
</p>

<p align="center">
  <a href="https://github.com/ElAmine01/ICP/actions/workflows/tests.yml"><img src="https://github.com/ElAmine01/ICP/actions/workflows/tests.yml/badge.svg" alt="テスト" /></a>
  <a href="https://github.com/ElAmine01/ICP/releases"><img src="https://img.shields.io/github/v/release/ElAmine01/ICP?label=release" alt="最新リリース" /></a>
  <a href="../../LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="MIT ライセンス" /></a>
  <img src="https://img.shields.io/badge/Claude%20Code-plugin-D97757" alt="Claude Code プラグイン" />
  <img src="https://img.shields.io/badge/python-3.8%2B-3776AB?logo=python&logoColor=white" alt="Python 3.8+" />
</p>

---

## 目次

- [project-forge を使う理由](#project-forge-を使う理由)
- [処理の流れ](#処理の流れ)
- [機能](#機能)
- [クイックスタート](#クイックスタート)
- [プロジェクトに生成されるもの](#プロジェクトに生成されるもの)
- [リポジトリ構成](#リポジトリ構成)
- [ロードマップ](#ロードマップ)
- [セキュリティ](#セキュリティ)
- [コントリビュート](#コントリビュート)
- [ライセンス](#ライセンス)

## project-forge を使う理由

プロジェクトに Claude Code を設定するには、数百もの skill、hook、ルール、エージェント、MCP サーバーの中から適切なものを見つけ出す必要があります。project-forge はその作業を代わりに行います。Web アプリ、Roblox のゲーム、Minecraft の Mod、Blender の映像、リバースエンジニアリングの調査など、**あらゆる種類のプロジェクト**に対応します。

1. リポジトリ（コード、設定ファイル、git 履歴）を**分析**します。空のリポジトリから始めることもできます。
2. 分析で分からなかったことだけを**ヒアリング**します。
3. あなたのドメインにすでにあるものを（同意を得たうえで）**調査**します：参考リポジトリ、skill、MCP サーバー。
4. すべての項目に分析結果または回答という根拠を付けた**計画を提案**します。プロジェクトが納品すべき成果物から組み立てた、**専門サブエージェントのチーム**も含まれます。
5. アドバイザーエージェントが**計画をレビュー**し、改善点を提案します：足りない役割、より適したツール、テスト、CI など。
6. 承認後に設定を**生成**します：`CLAUDE.md`、`.claude/settings.json`、ルール、skill、エージェント、hook。
7. **あなた**が選んだカタログから**外部 skill を取り込み、プロジェクトに合わせて書き直します**。隔離とセキュリティ分析を経て、そのままコピーすることはありません。
8. 保護された教訓ファイルを通じて、あなたの修正から**学習**します。

目標は、**セキュリティを決して犠牲にせず**、できる限り自律的に動く Claude を、整理された保守しやすいリポジトリで実現することです。project-forge が用意するのはプロジェクトの Claude Code の骨格であり、プロジェクトそのものを作るわけではありません。

## 処理の流れ

```
分析 ─► ヒアリング ─► ドメイン調査 ─► 計画 + チーム ─► アドバイザー ─► 承認 ─► 生成 ─► チェック ─► 外部 skill
        (あなた)      (任意、あなた)   (検証済み)        (あなた)         (あなた)          (自動)      (あなた、1 件ずつ)
```

| ステップ | 担当 | 内容 |
|---|---|---|
| 分析 | `analyst`（sonnet）+ `explorer`（haiku） | 読み取り専用でリポジトリを棚卸し：スタック、コマンド、構成。 |
| ヒアリング | メインモデル | 足りない質問だけ。回答は `.claude/profile.md` に保存。 |
| ドメイン調査 | `researcher`（sonnet） | Web、GitHub のメタデータ、skills.sh のインデックス。発見のみで、何もダウンロードしません。 |
| 計画 + チーム | メインモデル + `forge_tool.py team` | 成果物の表（ツール → 作成担当 → 検証担当）、役割、skill、ルール、権限。チームは機械的に検証されます。 |
| アドバイザー | `advisor`（opus、読み取り専用） | 事実に基づく改善提案を最大 10 件。採用した提案は計画を変更するか、**最初のミッション**になります。 |
| 生成 | `generator`（sonnet） | 承認された内容だけを書き込みます。既存ファイルを黙って上書きすることはありません。 |
| チェック | `forge_tool.py check` + `reviewer`（sonnet） | 機械的なチェックの後、判定が**承認**になるまでレビュー。 |
| 外部 skill | `scout`、`security`（opus）、SkillSpector | コミット固定、隔離、分析、プロジェクト向けの書き直し、あなたの承認。 |

その後 `/mission <タスク>` と入力すると、メインの Claude が**プロジェクトリーダー**となってチームを動かします。リーダー自身は何も作りません。

## 機能

### プロジェクトのために組まれるチーム

- **固定のテンプレートではなく、プロジェクトごとに編成。** `init` はまずプロジェクトが納品すべきもの（コード、データ、3D モデル、サウンド、マップ、ドキュメントなど）を挙げ、それぞれについてツール、作成する役割、検証する役割を決めます。
- **検証されるルール**：タスクごとに適切なモデル（棚卸しは haiku、作成と判断は sonnet、アーキテクチャと信頼できないコンテンツは opus）、最小限のツール、役割には `Agent` もネットワークも与えない、`Bash` は制限付き、検証担当は書き込まない、作成する役割と検証する役割が最低 1 つずつ。
- **役割ごとに事前読み込みされる skill**（`conventions-projet`、`metier-<役割>`、`outils-<ツール>`）。プロジェクトから生成するか、あなたが選んだ外部の部品を取り込んで作ります。
- **プロジェクトリーダー**（`/mission`）：計画し、チームを動かし、あなたの「完了」の基準で検証します。1 タスクあたりの試行は最大 3 回です。

### 決定的に動作するセキュリティ hook

5 つの `PreToolUse` hook。Linux、macOS、Windows で自動テストされています：

| Hook | ブロックするもの |
|---|---|
| `block-destructive` | 危険な再帰削除、`sudo`、`git push --force` や `main` への push、`git reset --hard`、`git clean -f`、ディスクのフォーマット、`curl … \| sh` など |
| `protect-secrets` | `.env*`、鍵（`*.pem`、`id_rsa*` など）、認証情報ファイルへのあらゆるアクセス |
| `confine-to-project` | プロジェクトフォルダー外への書き込み |
| `model-router` | 想定と異なるモデルで起動されたプラグインのエージェント、または計画外の委任 |
| `fetch-allowlist` | 許可リスト外へのプラグインのエージェントによる Web アクセス、秘密情報に見える検索クエリ |

### 外部 skill は決してそのままコピーしない

- **あなた**が選んだカタログからのみ取り込みます。ソフトウェアプロジェクトには [ECC](https://github.com/affaan-m/ECC)（MIT）をチェック済みの状態で提案し、検証済みの**スターターキット**も用意しています。
- `git ls-remote` によるコミット固定、SHA-256 フィンガープリント、隔離、project-forge 独自のスキャナーと [SkillSpector](https://github.com/NVIDIA/SkillSpector)（静的解析と LLM による解析）、さらに `security` エージェント（opus）による確認。
- skill、エージェント、ルール、作業手法のいずれも、プロジェクトに合わせて**書き直され**、レビューを経て、出所とともに `forge.lock.json` に記録されます。

### メモリと監査

- **`.claude/lessons.md`**：あなたの修正と確認された失敗から得た教訓だけを、唯一の入口（`forge_lessons.py`）からあなたの承認を得て書き込みます。
- **`/project-forge:audit`**：設定、教訓、機密操作のログを読み直し、修正を 1 つずつ提案します。

## クイックスタート

必要なもの：最近の Claude Code、`git`、Python 3.8 以上、`bash`（Linux、macOS、または Windows の Git Bash / WSL）。

```bash
git clone https://github.com/ElAmine01/ICP.git project-forge
claude --plugin-dir ./project-forge
```

次に、設定したいプロジェクトの中で実行します：

```text
/project-forge:init
```

任意（外部 skill を使う場合）：[SkillSpector](https://github.com/NVIDIA/SkillSpector) をインストールします。例：`uv tool install --python 3.13 git+https://github.com/NVIDIA/skillspector.git`。なくても他の機能はすべて動作し、外部 skill が追加されないだけです。

マニフェストの検証とテストの実行：

```bash
claude plugin validate ./project-forge
bash project-forge/tests/run.sh
```

> マーケットプレイスへの公開は、最初の公開リリースで行う予定です。

## プロジェクトに生成されるもの

承認された計画に含まれるものだけを、それぞれ出所を付けて生成します：

```
CLAUDE.md                 # コマンド、規約、チーム、最初のミッション
.claude/settings.json     # 操作レベルごとの権限
.claude/rules/
.claude/skills/           # 役割の skill、/mission
.claude/agents/           # 役割ごとに 1 つのエージェント
.claude/hooks/            # セキュリティ hook のコピー（任意）
.claude/profile.md        # ヒアリングの回答
.claude/lessons.md        # 学んだ教訓
.claude/forge.lock.json   # インストールしたもの：出所 + フィンガープリント
```

設定はいつでも確認できます：

```bash
python3 <プラグインのパス>/scripts/forge_tool.py check --project .
```

## リポジトリ構成

```
project-forge/
├── .claude-plugin/plugin.json   # マニフェスト
├── skills/                      # init、interview、generate、research、audit
├── agents/                      # analyst、explorer、generator、scout、researcher、
│                                # security、reviewer、advisor
├── hooks/                       # hooks.json、5 つの hook、lib/（Python のロジック）
├── scripts/                     # forge_tool.py、forge_quarantine.py、forge_lessons.py
├── registry/allowlist.json      # 許可されたソース、提案カタログ、スターターキット
├── tests/                       # 自動テスト（GitHub Actions）
└── docs/                        # 翻訳版 README
```

設計ドキュメント（[VISION.md](../../VISION.md)、[SECURITY.md](../../SECURITY.md)、[CHANGELOG.md](../../CHANGELOG.md)）はフランス語で書かれています。

## ロードマップ

| バージョン | 内容 | 状態 |
|---|---|---|
| v0.1 | セキュリティ hook、テスト、CI | ✅ リリース済み |
| v0.2 | `init` と `interview`、`analyst` と `explorer`、`model-router` | ✅ リリース済み |
| v0.3 | `generator`：オーダーメイドの skill、ルール、エージェント | ✅ リリース済み |
| v0.4 | 外部 skill：`research`、`scout`、`security`、SkillSpector、書き直し | ✅ リリース済み |
| v0.5 | 保護されたメモリ、機密操作のログ、`audit` | ✅ リリース済み |
| v0.6 | プロジェクトチーム：ドメイン調査、役割ごとの skill、`/mission`、自律レベル、ECC スターターキット | ✅ リリース済み（0.6.0） |
| 未リリース | プロジェクトごとのチーム編成、成果物の表、アドバイザーエージェント、skills.sh 検索 | ✅ `main` に反映済み |
| v0.7 | 検証済みで役割ごとに割り当てる MCP サーバー、信頼できないコンテンツの隔離ゾーン | 🚧 次期 |

## セキュリティ

hook はリスクを大きく下げますが、すべてを保証するものではありません。プロンプトインジェクションを完全に防げるシステムは存在しません。保護されているもの、されていないもの、脆弱性の報告方法は [SECURITY.md](../../SECURITY.md) を参照してください。

## コントリビュート

コントリビューションを歓迎します。[CONTRIBUTING.md](../../CONTRIBUTING.md)（英語）を読み、[行動規範](../../CODE_OF_CONDUCT.md)に従ってください。

## ライセンス

[MIT](../../LICENSE)
