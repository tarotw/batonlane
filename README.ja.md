<div align="center">

<img src="docs/images/logo.svg" width="72" alt="Batonlane logo">

# Batonlane

**Claude Code、Codex、OpenCode で共有する、セルフホスト型のチケットキューとワークフロー引き継ぎサーバー**

[![License: Apache 2.0](https://img.shields.io/badge/license-Apache_2.0-1b4b9b)](LICENSE)
![Status: early](https://img.shields.io/badge/status-early-orange)
![Python 3.12+](https://img.shields.io/badge/python-3.12+-1b4b9b)
![PostgreSQL 15+](https://img.shields.io/badge/PostgreSQL-15+-1b4b9b)

[English](README.md) · [繁體中文](README.zh-TW.md) · [简体中文](README.zh-CN.md) · **日本語** · [한국어](README.ko.md)

[クイックスタート](#クイックスタート) · [仕組み](#仕組み) · [ドキュメント](#ドキュメント) · [現在の状況](#現在の状況)

</div>

Batonlane は、人と AI コーディングエージェントが時間のかかる仕事を一緒に終わらせるためのサーバーです。ある人が Claude Code で始めた作業を、
同僚が Codex で引き継ぎ、別の人がブラウザーでレビューし、時間のかかる手順は夜間に無人のワーカーが進めます。全員が同じ
[エージェントスキル](skill/batonlane-tickets/SKILL.md)を入れるだけで、MCP サーバーやプラグインの設定は不要です。

作業の状態は会話の中ではなく、あなたのサーバーに保存されます。どのセッションも捨ててかまいません。次の人は使い慣れたツールでチケットを受け取り、
それまでの決定と作成されたファイルを確認できます。

<a href="docs/video/batonlane-en.mp4"><img src="docs/images/video-en.png" width="640" alt="紹介動画を見る（85 秒、英語、英語字幕付き）"></a>

[紹介動画を見る（85 秒、英語、英語字幕付き）](docs/video/batonlane-en.mp4)。[中国語版](docs/video/batonlane-zh-TW.mp4)もあります。

![ワークフロー作成画面。担当者ごとにレーンが分かれたフロー図と、その横のインタビュー](docs/images/builder-en.png)

## なぜ Batonlane か

| チームでコーディングエージェントを使うときの問題 | Batonlane の場合 |
|---|---|
| 経緯が誰か一人のチャットに閉じ込められる | 手順が終わるたびに、要約、決定事項、次の作業、リスク、ファイルを引き継ぎとして残す |
| 人によって使うツールが違う | Claude Code、Codex、OpenCode が同じキューからチケットを受け取る |
| 誰が何を承認したのか分からない | 承認ゲート、レビュー担当者の指定、書き換えられない履歴 |
| 各チームのスキルが他の人に見つからない | git リポジトリから読み込む一つのカタログ |
| 仕事の進め方が人の頭の中にしかない | インタビューを通じて、誰でも開始できるワークフローにする |

**向いている仕事:** テストサイクル、リリース、不具合調査など、複数の人の手を渡り、数時間から数日かかるもの。**向いていない仕事:**
一人が一つのセッションで終えられるもの。その場合はエージェント自身のタスクリストで十分です。

## 機能

- **共有チケットキュー。** 依存関係、優先度、再試行、スケジュール、共有機材の同時使用数の制限に対応。
- **エージェントと人の間の引き継ぎ。** 手順を同僚に渡す、2 時間後に延期する、理由を付けて前の手順に差し戻すことができます。
- **決めるのは人。** 承認、レビュー、質問への回答はブラウザーで行います。利用者が接続したエージェントは承認できません。
- **ワークフロー作成画面。** 仕事の進め方を質問し、手順に合うスキルを探し、足りないものを示します。OpenAI 互換の言語モデルを接続でき、
  モデルがなくても組み込みの質問で使えます。
- **画面上で手順を実行。** 自分のエージェントがなくても、組み込みのエージェントと一緒に手順を進められます。許可した MCP サーバーを通じて動き、変更の前に必ず確認します。言語モデルが必要です。
- **スキルカタログ。** 各チームの `SKILL.md` フォルダーを集め、手元のコピーが古くなると知らせます。
- **無人ワーカー。** runner がコンテナー内でチケットを受け取り、エージェントや自作のスクリプトを起動します。
- **自分のネットワーク内で動作。** ステートレスなサーバー一つと PostgreSQL だけで、Docker または Kubernetes に配置できます。
  LDAP と Active Directory でのサインインに対応。画面は英語と繁体字中国語で、日本語はまだありません。

## 仕組み

```mermaid
flowchart LR
  subgraph tools["各自のツール"]
    CC["Claude Code"]
    CX["Codex"]
    OC["OpenCode"]
  end
  RUN["Runner<br/>無人"]
  WEB["ブラウザー<br/>作成、承認、回答"]
  subgraph server["あなたのサーバー"]
    API["Batonlane<br/>キュー、スケジューラー、画面"]
    DB[("PostgreSQL")]
  end
  CC -->|skill| API
  CX -->|skill| API
  OC -->|skill| API
  RUN --> API
  WEB --> API
  API --- DB
```

1. **作成:** ブラウザーでワークフローを作るか、[YAML](examples/workflows/regression.yaml) で書きます。
2. **開始:** Batonlane がケースを作り、手順ごとにチケットを一枚用意します。
3. **作業:** エージェントに「次は何をすればいい？」と聞きます。エージェントがチケットを受け取り、作業し、ファイルを添付して、引き継ぎを書きます。
4. **判断:** ゲートのある手順では、人が承認するか差し戻します。
5. **継続:** 次の手順は、必要な情報とともに次の人のツールに渡ります。

![「Review」画面。同僚の成果物と報告書を確認し、承認または差し戻しできる](docs/images/review-en.png)

### 用語

| 用語 | 意味 |
|---|---|
| **case** | 仕事全体。例:「ビルド 12 の検証」 |
| **ticket** | ケースの中の一つの手順。同時に持てるワーカーは一つだけ |
| **lease** | チケットを持つ期限付きの権利。いなくなったワーカーは権利を失い、遅れて戻っても書き込めない |
| **handoff** | ワーカーが残す引き継ぎ: `summary`、`decisions`、`next`、`risks` |
| **workflow** | チケットを生成する、バージョン付きの YAML テンプレート |
| **gate** | 手順の開始前に人が承認する、または完了後に人がレビューする |
| **resource** | 同時に使える数が限られた共有機材 |

完了したチケットを再び開くことはありません。`rework` はやり直す手順をコピーするので、履歴は書き換わりません。

## クイックスタート

Docker と Compose が必要です。次のコマンドは、架空の利用者とスキルを使い、言語モデルなしで Batonlane を起動します。

```sh
git clone https://github.com/tarotw/batonlane.git && cd batonlane
printf 'BATONLANE_DB_PASSWORD=%s\nBATONLANE_ADMIN_TOKEN=%s\n' "$(openssl rand -hex 16)" "$(openssl rand -hex 32)" > .env
docker compose -f compose.yaml -f compose.demo.yaml up -d --build --wait
```

`http://localhost:8080` を開き、`alice` / `alice-demo` でサインインして、*Workflows → New workflow* を選びます。

**エージェントを接続します。** Python 3.9 以降が必要です。

```sh
curl -fsSL http://localhost:8080/install.py | python3 -
python3 ~/.agents/skills/batonlane-tickets/scripts/batonlane.py login --url http://localhost:8080
```

ブラウザーでコードを確認したら、エージェントに「次は何をすればいい？」と聞いてください。Codex は既定でネットワークを遮断し、
`localhost` にも接続できません。[Codex の設定](docs/en/agents.md#codex)を参照してください。

**初めての方へ:** [最初の一歩](docs/en/quickstart.md)（英語）では、一つの仕事を Alice から Bob へ渡し、また戻すまでを約 10 分で体験できます。
続けて[サンプル](examples/README.md)（英語）もお試しください。

**本番で使う場合は、** サーバーに DNS 名と HTTPS を用意し、社内ディレクトリに接続します。[サーバーの導入](docs/en/install.md)から始めてください。

## ドキュメント

詳しいドキュメントは英語と繁体字中国語のみです。

| ガイド | 内容 |
|---|---|
| [最初の一歩](docs/en/quickstart.md) | 手元のマシンで約 10 分。言語モデルは不要 |
| [サンプル](examples/README.md) | そのまま使える小さなワークフロー: 差し戻し、承認、並行ステップ、スクリプトのワーカー |
| [サーバーの導入](docs/en/install.md) | Docker、Kubernetes、トークン、スケジュール、通知、バックアップ、アップグレード |
| [エージェントの接続](docs/en/agents.md) | スキルのインストール、エージェント間の引き継ぎ、無人ワーカー |
| [ワークフローの作成](docs/en/builder.md) | インタビュー、LDAP サインイン、スキルカタログ、言語モデルの接続 |
| [画面上での手順の実行](docs/en/web-steps.md) | 他のシステムへの接続、本人確認、承認 |
| [技術リファレンス](docs/en/technical.md) | 構成、状態、スケジューリング規則、HTTP API、データベース、セキュリティ |
| [検証記録](docs/en/acceptance.md) | テスト結果と、まだ誰も試していないこと |

## 現在の状況

Batonlane は初期段階のソフトウェアです。詳細は[検証記録](docs/en/acceptance.md)にあります。

| 確認済み | 未確認 |
|---|---|
| 実際の Claude Code、Codex、OpenCode をまたぐ引き継ぎ 1 回(操作は一人) | 複数人のチームでの利用 |
| 人が行うすべての操作(ブラウザーの自動テスト) | プロジェクト外の人による利用 |
| OpenLDAP と Samba の Active Directory でのサインイン | Microsoft 純正の Active Directory |
| 組み込みの質問と擬似モデルによるインタビュー | 実際の言語モデルによるインタビュー |
| スクリプトを動かす runner | 実際のモデルを使う runner |
| Kubernetes マニフェストの検証 | 実際のクラスター、Windows、macOS |

クイックスタートは Docker で最初から最後まで実行済みです。ただし Debian のパッケージサーバーに接続できなかったため、サーバーと
デモ用ディレクトリには別のベースイメージを使いました。うまくいかない場合は、[issue を作成](https://github.com/tarotw/batonlane/issues)してください。

## セキュリティ上の制限

- **ゲートが管理するのは手順であり、各自の権限ではありません。** `work` トークンを持つ人は、ゲートのないケースを作れます。
  危険な操作は、それを実行するシステムの側で保護してください。
- **runner は、起動したエージェントに自分のトークンを渡し、** そのエージェントの確認プロンプトを無効にします。必ずコンテナー内で動かし、
  プロジェクトを限定した専用のトークンを使ってください。
- **`/metrics`、`/install.py`、`/skill.tar.gz` はログイン不要です。** サーバーを社内ネットワークに置くか、ingress でこれらのパスを遮断してください。
- `lab` などの capability は作業の割り当てに使うもので、権限ではありません。

## よくある質問

<details>
<summary><b>どのコーディングエージェントで使えますか？</b></summary>

Claude Code、Codex、OpenCode で確認しています。`SKILL.md` を読めてコマンドを実行できる他のツールでも動くはずです。それ以外からは
[HTTP API](docs/en/technical.md#http-api) を使えます。
</details>

<details>
<summary><b>MCP サーバーは必要ですか？</b></summary>

いいえ。スキルの中身は、説明書と依存パッケージのない Python スクリプト一つだけです。サーバーとは HTTP で通信します。
</details>

<details>
<summary><b>言語モデルや API キーは必要ですか？</b></summary>

いいえ。利用者は自分のエージェントを使い、ワークフロー作成画面には組み込みの質問があります。モデルを接続すると、インタビューがより柔軟になります。
エージェントを起動する無人ワーカーでは、そのエージェントがモデルに接続できる必要があります。
</details>

<details>
<summary><b>会話の内容は読まれますか？</b></summary>

エージェントとの会話がアップロードされることはありません。Batonlane が保存するのは、エージェントがチケットに書いた内容と添付したファイルです。
</details>

## 設定

| 変数 | 用途 |
|---|---|
| `BATONLANE_DATABASE_URL`、`BATONLANE_ADMIN_TOKEN` | 必須。管理者トークンは他のトークンの発行にだけ使う |
| `BATONLANE_PUBLIC_URL` | インストーラーとリンクに書き込まれるアドレス。DNS 名を使う |
| `BATONLANE_WEBHOOK_URL`、`BATONLANE_REMIND_HOURS` | 人の対応が必要なときの POST 先。最初のリマインダーまでの時間(既定は 24) |
| `BATONLANE_LDAP_*`、`BATONLANE_LLM_*`、`BATONLANE_CATALOG_*` | サインイン、言語モデル、スキル。[ワークフローの作成](docs/en/builder.md)を参照 |
| `BATONLANE_TICK_SECONDS`、`BATONLANE_DB_POOL` | 既定は 5 と 10 |
| `BATONLANE_URL`、`BATONLANE_TOKEN`、`BATONLANE_AGENT`、`BATONLANE_CAPABILITIES`、`BATONLANE_TICKET_TIMEOUT`、`BATONLANE_LEASE_SECONDS` | runner 用 |

## 開発

| フォルダー | 内容 |
|---|---|
| `server/` | HTTP API、スケジューラー、画面。Python 3.12 以降、FastAPI、PostgreSQL 15 以降 |
| `skill/batonlane-tickets/` | スキルとコマンドラインクライアント。Python 標準ライブラリのみ |
| `runner/` | 無人ワーカー |
| `deploy/` | Dockerfile と Kubernetes マニフェスト |

```sh
uv sync && uv run playwright install chromium
docker run -d --name batonlane-test-db -e POSTGRES_HOST_AUTH_METHOD=trust -p 127.0.0.1:5433:5432 postgres:17
BATONLANE_TEST_DSN=postgresql://postgres@localhost:5433/postgres uv run pytest -q
uv run ruff check . && uv run ruff format --check .
```

テストは専用のデータベースを作成し、終わると削除します。言語モデルは不要です。OpenLDAP の `slapd` があればサインインもテストし、
なければその分をスキップします。`BATONLANE_TEST_CHROMIUM` で手元の Chromium を指定できます。
[`service.py`](server/batonlane_server/service.py) を変更する前に、冒頭のコメントを読んでください。スケジューラーの正しさは、そこに書かれたロックの規則に依存しています。

不具合の報告、質問、翻訳の修正は、[issue](https://github.com/tarotw/batonlane/issues) または pull request でお寄せください。

## ライセンス

[Apache License 2.0](LICENSE)
