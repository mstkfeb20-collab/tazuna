# [プロジェクト名]

<!-- 案件では [ ] の部分を書き換える。60行以内に保つ（scripts/lint/common/agents-md-size.sh） -->

## 原則
1. 設計前に `docs/domain/invariants.md` を読み、業務の不変条件を破らない。
2. 完了条件は `docs/requirements/` の要件ID（REQ-xxx）で判断する。
3. 提出前に Lint とテストを通す。テストを消したり止めたりして通さない。
4. 既存コードと同じ書き方を優先する。用語は `docs/domain/glossary.md` に合わせる。
5. PRには実行したコマンドと結果を証拠として書く。要約だけで済ませない。
6. テスト仕様の行から作ったテストには、その行IDを `@Tag("S-26-xxx/D-xxxxx/n")` で付ける。作業一覧・テスト仕様の行のうち対応しなかったものは、PR の本文に「未対応: 行ID（理由）」の行で書く。
7. 業務の値（日数・率・年齢・人数・保持期間など）と状態の値を、コード・画面の雛形・メッセージに直書きしない。決まりは `docs/conventions.md` の「値の持ち方」。
8. 実装とテストの根拠にするのは、転記先（`docs/requirements/`・`docs/tasks/`）と DDL、それに ID で指された設計書の行だけにする。設計書は背景として読んでよいが、そこから決定を読み取って実装しない。転記先にない決定が要るときは推測せず質問にし、要件の「未決」に載っている見出しは実装もテストもせず PR の本文に「未対応: 行ID（未決）」と書く。頭に【一部未決】が付いた行は、決まっていない部分だけを実装せず「未対応: 行ID（一部未決）」と書く。それでも設計書の行を根拠にしたときは PR の本文に「設計書から: 行ID（理由）」の行で書く。

## コマンド
- 作業環境を揃える（作業の最初に1回）: `bash scripts/dev/setup.sh`。JDK（pom.xml の版）・Maven・openpyxl・Maven の依存を揃える。pip install や JDK・Maven の入れ直しを個別にしない。揃わなければ、足りないものを PR に書いて止まる
- Lint: `scripts/lint/run-all.sh`（作業のブランチでは origin/main を比べる元にして、CI の PR と同じ判定で流れる。エラーが0になるまで直してから終える）
- ビルドとテスト: `mvn -B verify`
- ID 設計（人か設計エージェントが実行する）: `python3 scripts/design/id_design.py list|scaffold|progress|export`。転記（設計書の変更がマージされると CI が実行し PR を出す。動かないときは人が実行する）: `python3 scripts/design/transcribe.py`

## 参照先
| 知りたいこと | 場所 |
| --- | --- |
| 次に何をするか（人への案内） | `.github/skills/base-navigator/`（`python3 scripts/report/next.py`）。分担と流れは `harness/how-to-develop.md` |
| 作業の進め方 | `.github/skills/base-task-workflow/` |
| テストの作り方 | `.github/skills/base-test-design/` |
| 画面モックを作る（画面の構成・デザインシステム） | `.github/skills/base-screen-mock/` |
| 実装の AI レビュー（頼まれたときだけ。自分の実装を自分で採点しない） | `.github/skills/base-code-review/` |
| 既存の設計書から業務ルールを抽出 | `.github/skills/base-spec-extraction/` |
| ID 設計書の置き場所と属性の例外を確認 | `.github/skills/base-design-check/` |
| システム方式（実行基盤・構成・振り分け・冗長化・連携）を決める（方式の相棒。業務の設計より先） | `.github/agents/system-architect.agent.md`。早見表は `harness/system-patterns.md`。ソフトウェアの方式（変更のシナリオ）も決める。変更の早見表は `harness/change-patterns.md` |
| 案を出す前に、上流と前の決定を引く | `python3 scripts/design/decisions.py 言葉…` |
| 決まりを変える前に、その行を指している行とコード（テストの `@Tag`・本体・DDL）を引く | `python3 scripts/design/refs.py to 行ID`（PR の全体は `refs.py changed --base origin/main`）。参照の書き方は `harness/line-refs.md` |
| 設計書のドラフトを書く・人と詰める（設計の相棒） | `.github/agents/design-partner.agent.md`。点検は別のエージェント `.github/agents/design-check.agent.md`（整合。スキル `base-design-review`）と `.github/agents/tech-check.agent.md`（技術。スキル `base-tech-review`） |
| 上流の入力（要求・外部設計・業務の説明） | `docs/upstream/`（読むだけ） |
| 業務ルール・用語・機能一覧 | `docs/domain/` |
| レイヤーと依存方向 | `docs/architecture.md` |
| 命名・作法 | `docs/conventions.md` |
| テーブル・列の意味と制約 | `db/schema/*.sql`（DDL が正。区分値の意味は列の説明が指す設計書の行） |

## 編集できないファイル
`docs/requirements/`、`docs/domain/invariants.md`、`docs/upstream/`、`base-*` スキル、`.github/agents/`、共通Lint、hooks、CI は hooks で保護されている。変更が必要なときはPRの説明に変更案を書く。
