# tazuna（手綱）

**AI を業務システムに安全に適用するための、設計品質の型。**
ID 設計 → 要件 → AI（GitHub Copilot）による実装 → 単体テストを、設計の1行ごとの ID でつなぐテンプレートリポジトリ。

## なぜ必要か

AI でコードを書く速さは、もう差にならない。差になるのは **業務知識・設計品質・レビュー品質** だ。

「要件を渡して AI が実装し、動いた」で済む開発もある。しかし業務システムでは、**動いたことは正しいことではない。** 正しさは業務ルールどおりかで決まる。そして AI は、

- 書かれていない業務ルールを、もっともらしく補って実装する。もっともらしいので、レビューで止まりにくい。
- 自分が作った文脈のまま、テストを書いて「確かめました」と言う。

設計で決めていないことは、AI がどれだけ速く書いても正しくならない。tazuna は次のことで、この穴をふさぐ。

| 差になるもの | tazuna がすること |
| --- | --- |
| 設計品質 | 決めたことを、設計書に1行1決定・行 ID つきで残す。書くべき項目（約200の設計項目）を型として持ち、抜けを機械で見つける |
| 業務知識 | 決まっていないことを AI に埋めさせない。AI は質問として人に返し、業務の決定は人がする |
| レビュー品質 | 設計の行 → 要件 → テストをたどれるようにし、PR ごとに「どの行を確かめたか」を出す。結合・総合テストは、作る人と試験する人を分けるため、ED・SP から試験チームが別に起こす |

**向いている開発:** 業務ルールが正しさを決めるシステム（SoR）、設計書を書いてレビューする開発
**向かない開発:** PoC・プロトタイプなど、動けば十分なもの

使うかどうかは、**進め方ではなく対象で決める。** 軸は「間違えたときのコストと、それを AI がもっともらしく埋める危険」。

| 対象 | 例 | tazuna |
| --- | --- | --- |
| SoR（業務の正しさが価値） | お金・状態の移り変わり・締切・他システムとの連携・法令が絡む機能 | 使う。ウォーターフォールでもアジャイルでも、設計の厳密さは同じ |
| SoE（試して直す速さが価値） | 画面の体験・新機能の検証・社内の小さなツール | 使わない。上流から直接実装し、テストと Lint で守る（別の実践パターン） |

マイクロサービスかどうかでは決めない。決済や予約のサービスは SoR で、モノリスでも周辺の画面だけなら SoE でよい。進め方（ウォーターフォールかアジャイルか）で変わるのは、設計の関門をどの単位で置くか（`harness/design-gate.txt` の一括か機能ごとか）だけ。

軽くはない。ただし人がやることは、Excel に機能一覧を書く・設計書を書く・AI の質問に答える・PR を承認する、の4つに絞り、残り（転記・追跡・次に何をするかの案内）はツールと案内役が受け持つ。

手綱は、馬が自分で走るのを止めずに方向だけを導く道具。tazuna も同じで、AI に手順を細かく教えるのではなく、**正しい方向へ探索し、自分で検証・修正できる環境**を用意する。人間は業務の決定・完了条件・最終判断を握る。

## 入口はひとつ：「次は何をすればいい？」

使い始めも、途中で迷ったときも、Copilot のチャットで **「次は何をすればいい？」** と聞く（Copilot が使えないときは `python3 scripts/report/next.py`）。案内役（スキル `base-navigator`）がリポジトリと GitHub（または GitLab）の状態を読み、止まっているものから順に、誰が・何を・どうやって進めるかを示し、一緒に進める。このページや `harness/` の資料は、案内の中で必要になったときに開けばよい。

案内する範囲は次のとおり。tazuna の範囲は**単体テストまで**で、結合・総合テストは、作る人と試験する人を分けるため、ED・SP から試験チームが別に起こす。

```
立ち上げ → 機能一覧 → 書類一覧 → 設計書のひな形 → 設計書 → 転記 → issue → 実装 → マージ → 結合テストへ引き渡す
                                     ▲                                                          │
                                     └──────────── 不具合の issue（原因を切り分けて戻す） ◀────────┘
```

## 何が入っているか

```
repo-root/
├─ AGENTS.md                     # エージェントが常に読む索引（60行以内）
├─ .github/
│  ├─ CODEOWNERS                 # パスごとの承認者
│  ├─ pull_request_template.md   # 実行結果と証拠の欄
│  ├─ ISSUE_TEMPLATE/bug.md      # 不具合（結合・総合テストなどから戻す入口）
│  ├─ skills/
│  │  ├─ base-navigator/         # 案内役：次に何をするか（入口）
│  │  ├─ base-task-workflow/     # 調査→実装→検証→PR（型）
│  │  ├─ base-test-design/       # 要件からテストを作る（型）
│  │  ├─ base-code-review/       # 実装の AI レビュー（頼まれたときの助言。/base-code-review）と指摘の記録（型）
│  │  ├─ base-harness-improvement/ # ミスを防ぐ層を決める（型）
│  │  ├─ base-spec-extraction/   # 既存の設計書から守りたいものを抽出（型）
│  │  ├─ base-design-check/      # ID 設計書の置き場所と属性の例外を確認（型）
│  │  ├─ base-tech-review/       # 設計書の技術の点検（型）
│  │  └─ proj-example-reservation/ # proj スキルの見本
│  ├─ agents/
│  │  ├─ system-architect.agent.md # 方式の相棒：実行基盤・構成・基盤との境目を先に決める（型）
│  │  ├─ design-partner.agent.md # 設計の相棒：ドラフトを一気に書き、人と詰める（型）
│  │  ├─ design-check.agent.md   # 点検役：別の目で設計書の整合を点検して記録する（型）
│  │  └─ tech-check.agent.md     # 技術の点検役：処理・データ・方式が業務の決定を満たし本番で動くかを点検して記録する（型）
│  ├─ hooks/
│  │  ├─ tazuna-guard.json       # Copilot の hooks 設定
│  │  ├─ deny-commands.txt       # 禁止コマンド
│  │  ├─ protected-paths.txt     # エージェントが編集できないパス
│  │  ├─ scripts/                # guard.sh・lint-after-edit.sh
│  │  └─ tests/                  # hooks の自己テスト
│  └─ workflows/verify.yml       # CI（Lint・hooksテスト・mvn verify）
├─ docs/
│  ├─ upstream/                  # 上流の入力（要求・外部設計・業務の説明）。設計エージェントが読む
│  ├─ design/                    # ID 設計
│  │  ├─ ID設計.xlsx             # 原本。機能一覧（人が書く）ともとになる設計書の行 → 書類一覧・進め方のシート（自動）、型（書類の種類・記載項目・設計項目）
│  │  ├─ ID設計.md               # Excel の書き出し（PR で差分を読む・ツールが読む）
│  │  ├─ decisions.md            # 決定の記録（人が答えた決定を DR 番号で。案内役が書く。人の決定の印が指す）
│  │  └─ S-22-001_予約登録.md など # 設計書（1書類1ファイル。案件で書く）
│  ├─ requirements/              # 要件・完了条件（REQ-xxx）。ID 設計から転記した分も入る
│  ├─ domain/                    # 不変条件・用語集・機能一覧
│  │  └─ candidates/             # 既存の設計書から抽出した候補（承認前。base-spec-extraction）
│  ├─ tasks/                     # ID 設計から転記した作業一覧（実装の issue から参照）
│  ├─ architecture.md
│  └─ conventions.md
├─ scripts/design/
│  ├─ id_design.py               # 書類一覧・ひな形の作成、進み具合、Excel の書き出し
│  ├─ transcribe.py              # 設計書を振り分け先（要件・作業一覧など）へ転記する
│  ├─ catalog.py                 # Excel と書き出しの読み書き
│  ├─ refs.py                    # 行どうしの参照の逆引き（この行を指している行とコード・PR で変えた行を指す行・refs.json の書き出し）
│  └─ code_refs.py               # 行の参照の読み方（決まりは harness/line-refs.md）と、テストの @Tag・本体コードと DDL のコメントの読む所（refs.py・report.py・COMMON-022〜024 が使う）
├─ scripts/report/report.py     # PR 単位・日次のレポート（読むだけ。CI が PR と issue にコメントする）
├─ scripts/report/gitlab.py     # GitLab で運用するときの MR・issue の読み書き
├─ .gitlab-ci.yml               # GitLab で運用するときの CI（.github/workflows と同じことをする）
├─ scripts/design/review_pack.py # 設計書レビューの材料（同じ設計項目の行・定義の一覧・決定とテスト仕様）
├─ scripts/report/next.py       # 案内役：次に何をするか（読むだけ。base-navigator スキルが使う）
├─ scripts/lint/
│  ├─ run-all.sh                 # 全チェックを実行
│  ├─ lib.sh                     # 「内容・理由・修正・参照」を出す共通関数
│  ├─ common/                    # 汎用チェック（型）。ID 設計書の置き場所・転記漏れ・DDL の説明も検査
│  ├─ tests/                     # Lint・転記ツール・ID 設計のコマンドの自己テスト
│  └─ domain/                    # 業務固有チェック（案件で作る）
├─ db/schema/                    # DDL（テーブル・列の正。全テーブル・全列に説明、範囲は CHECK 制約）
├─ src/                          # Java の見本（ツアー予約・ArchUnit）
└─ harness/
   ├─ GUIDE.md                   # 運用ガイド（人向け）
   ├─ design-and-transcription.md # 設計書と転記先の違い・1行がどこへ移るか（人向け）
   ├─ how-to-develop.md          # 開発の回し方（人とエージェントの分担・使い分け・流れ）
   ├─ line-refs.md               # 行の参照の書き方（書く形・使わない形。読む部品と Lint COMMON-024 のテストの元）
   ├─ quality.md                 # 品質の考え方（工程ごとに何を見て・測り・判断するか）
   ├─ rule-log.md                # 違反の記録
   └─ metrics.md                 # 品質の記録・月次の指標
```

考え方と運用のルールは [harness/GUIDE.md](harness/GUIDE.md) を参照。設計書に何を書き、要件・テスト仕様・作業一覧にどう渡るかは [harness/design-and-transcription.md](harness/design-and-transcription.md)。品質管理の対象と指標（AI が書くときに何が変わるか）は [harness/quality.md](harness/quality.md)。

## ID 設計から実装までの進め方

**人とエージェントの分担・エージェントの使い分け・流れ・はまりやすいところは [開発の回し方](harness/how-to-develop.md) にまとめてある。使う人は最初に読む。**

| 段階 | すること | 誰が（エージェント） | 承認 |
| --- | --- | --- | --- |
| 準備 | `ID設計.xlsx` の「進め方」シートの 1〜5：何を作るか（書類の種類の「状態」と「もと」）と何を書くか（記載項目の「記載」）を決め、機能一覧に外部設計で決まっている範囲を書き、書類一覧を作る（`id_design.py list` → `scaffold`）。上流の入力を `docs/upstream/` に置く | 社員 | 社員 |
| ① 設計 | 設計書のドラフトを一気に書き、AI が仮に置いた業務の判断（「（案）」）を人が確かめる。点検役が別の目で整合と技術を点検し、人が業務（社員）と技術（案件リーダー）をレビューしてマージ | 設計の相棒 `design-partner`・点検役 `design-check`・技術の点検役 `tech-check` | 社員・案件リーダー |
| ② 要件を決める | 設計書の変更が入ると CI が転記の PR を出す。機能の横断面を確かめてマージ（CI が動かなければ `transcribe.py`） | CI | 社員 |
| ③ 実装 | 要件とテスト仕様からテストと実装を書く。PR に `対象要件: REQ-xxx` を書く | 実装（素のエージェント） | 案件リーダー |
| ④ マージ | Lint とゲート（対象要件のテスト・カバレッジ・ミューテーション・セキュリティ）を通してマージする | CI | — |
| ⑤ 引き渡し | 単体テストで確かめていないテスト仕様の行（未決・結合テストへ引き渡し）を試験チームに渡す。結合・総合テストはここから先（tazuna の範囲外） | 案内役 `next.py` | 社員 |
| 不具合 | 結合・総合テストなどで見つかった不具合は、issue のテンプレート「不具合」で戻してもらう。原因区分（設計・転記・実装・ハーネス）で直す場所を分ける | 社員 | 社員 |

**複数人で進めるときは、設計書を書き始めたらまずドラフトの PR（GitLab ではドラフトの MR）を出す。** 手元の変更は他の人から見えないため。進み具合は、全員に同じく見えるよう、統合先のブランチの内容と開いている PR だけで決める。

| 状態 | 決め方 |
| --- | --- |
| 未着手・必須不足・（案）あり・完了 | 統合先のブランチ（既定は既定のブランチ。`--base origin/develop` や環境変数 `TAZUNA_BASE_BRANCH` で変えられる）の内容 |
| （案）あり | 必須の見出しは埋まったが、業務の見出しに AI の仮置き「（案）」が残る（土台をマージしたあとの仕上げ前）。一覧の「（案）」の列に行数が出る |
| 執筆中 | その設計書を触っている、ドラフトの PR がある |
| レビュー中 | その設計書を触っている、ドラフトでない PR がある |
| 手元で変更中（PR なし） | 自分の手元だけで変えている（`progress` を実行した本人にだけ出る。ドラフトの PR を出す合図） |

全体は日次レポート（統合ブランチの書類の状態と、開いている PR で書いている・レビュー中の書類）で見る。手元では `git fetch` の後に `python3 scripts/design/id_design.py progress` で見られ、一覧（進捗・網羅状況。転記の要・済、要件ごとの未実装・テストあり）は `.tazuna-local/進捗.xlsx` に出る。この一覧はコミットしない（人ごとに中身がずれ、Excel は git でマージできないため）。`ID設計.xlsx` には書かない。Excel を直したら `id_design.py export` で書き出し（`ID設計.md`）も作り直し、一緒にコミットする。Excel を読むコマンドには `pip install openpyxl` が要る。 書類の種類の「もと」は、何が決まるとその書類が1枚ずつできるか（機能一覧の列か、設計書の見出しの行）。手順と書類ができる前後関係は「進め方」シートにある（ツールが作る）。Excel の列は、誰が埋めるかで色を分けている（黄: 人が書く・決める、緑: 型の値だが案件で変えてよい（書類の種類の「状態」、記載項目の「記載」）、灰: ツールが作る、青: 型で変えない）。先頭の「凡例」シートに意味と進め方がある。色が崩れたら `id_design.py paint` で付け直す。

### 次に何をするか（案内役）

Copilot のチャットで「次は何をすればいい？」と聞くと、スキル `base-navigator` が `python3 scripts/report/next.py` で状態を読み、止まっているものから順に、誰が・何を・どうやって進めるかを案内して一緒に進める。立ち上げが済んでいないファイル、CI の承認待ち、Copilot の質問、不具合の issue、レビュー待ちの PR、転記が要る設計書、issue のない要件、必須の見出しが空の設計書、機能一覧と書類一覧のずれを見る。すべての要件にテストがあれば、結合テストへの引き渡しを出す。

PR・MR の「レビュアーに判断してほしいこと」の質問には、上から 1, 2, 3… と番号が付く。答えた人は本文を直さず、コメントに「回答: 1」（いくつかなら「回答: 1, 3」、今は決められないものは「保留: 2」）の行を書く。Copilot が作った PR の本文を人が編集すると、Copilot が本文（対象要件・未対応・設計書から）を書き換えなくなり、CI とレポートがずれるため。`--issue REQ-xxxxx` で要件を実装する issue の下書きを出す。業務の決定・承認・マージは人がする。

### 開発期間のレポート

- **PR 単位:** CI が PR にコメントする（`scripts/report/report.py pr`）。対象要件ごとに、テスト仕様の行がテストで確かめられたか（テストに付けた `@Tag("S-26-xxx/D-xxxxx/n")` を数える）、作業一覧の行のうち PR の本文に「未対応: 行ID（理由）」と書いたもの、「設計書から: 行ID（理由）」と書いた設計書の行（転記先にあるか、ないか）、テストと Lint の結果、保護ファイルに触れていないかを出す。
- **日次:** `.github/workflows/tazuna-report.yml` が平日の朝に、統合ブランチごとの issue「日次レポート（ブランチ名）」にコメントする。状態が変わった書類、新しく決まった要件、テストありになった要件、コミットを出す。対象はリポジトリの変数 `TAZUNA_REPORT_BRANCHES`（空白区切り、既定は `develop`）。main を商用リリース版にする運用では main を対象にしない。
- **issue の開き直し:** `.github/workflows/tazuna-reopen.yml` が、PR のマージで閉じた issue のうち、PR の本文に閉じる書き方（Fixes #n など）がないものを開き直す。Copilot が Development の欄で結び付けた issue は、本文に書いていなくても閉じるため。GitHub だけ

### 設計書の書き方の決まり

- 書類の種類の番号（S-xx）は意味を持たない。共通か機能別かは「区分」、機能の中心の書類（処理設計書）とテスト仕様の書類は「役割」の列で決まる。使わなくなった種類は「状態」を「廃止」にする（番号は再利用しない）。
- 業務の決まりから出た行（ほかの書類の処理・メッセージ・画面・テスト仕様）には、元の行の ID（「（S-22-012/D-04004/7）」、同じ書類なら「（D-04004/7）」、同じ見出しなら「[6]」）か決定の記録の番号（DR-0017）を書く。参照の書き方は `harness/line-refs.md` の1か所に決め、読む部品（`scripts/design/code_refs.py`）はその表の例をテストにしている。書き方の違う参照（全角の「／」・空白・桁の違い・書類の種類だけの「S-20/…」・「、/9」・「・9」など）は Lint COMMON-024 が警告し、PR で足した・変えた行では止める。テスト仕様の行は、確かめる設計書の行を必ず書く。元の行を変えるときは `python3 scripts/design/refs.py to 行ID` で指している行を引いて揃える。廃止した行を指したまま残さない（Lint COMMON-022）。テストの `@Tag`・本体コードと DDL のコメントに書いた行 ID も、`refs.py to`・`changed` が設計書の行の後に出す（読む所は `scripts/design/code_refs.py`）。廃止した行・ない行を指す `@Tag` は Lint COMMON-023 が警告し、そのテストを変えた PR で止める。外の道具（影響分析など）は `refs.py export --out refs.json` の書き出しを読む（形は `refs.py` の説明）。
- 図（Mermaid など）や表は、それを説明する行「- [n] 本文」の直下に2文字字下げして書く。行と一緒に転記される。どの行にも付いていない図は Lint（COMMON-007）で止まる。
- テーブル・列の正は DDL（`db/schema/*.sql`）。全テーブル・全列に説明（COMMENT）を書き、値の範囲は CHECK 制約で書く。区分値の列の説明には、値の意味を決めたコード定義書の行（例 `S-15-001/D-05005/1`）を書く（Lint COMMON-010）。エンティティと関連（ER 図）と正規化の方針はデータモデル設計書（S-20）、DDL に書けない決定（保持期間・データ量・索引の理由など）はテーブル設計書（S-16）に書く。
- どのテーブルを作るかは、データモデル設計書（S-20）の「テーブル一覧」（D-05020）に1行1テーブルで書く（行の先頭に物理名）。テーブル設計書（S-16）はこの行ごとに書類一覧にでき、DDL に書けない決定（インデックスの理由・データ量・保持期間など）だけを書く。DDL は一覧の行ごとに `db/schema/<テーブル>.sql` を書く。一覧にあって DDL がないもの、DDL があって一覧にないもの、処理設計書の CRUD（D-05006）に出てくる名前が一覧にも DDL の列にもないものは Lint（COMMON-007）が警告する。設計書レビューの材料（`review_pack.py`）には、テーブルごとに CRUD の行を逆引きした一覧が出る。

## 指南書（テンプレートの外）

導入の考え方・役割分担・立ち上げ手順をまとめた [新規プロジェクト向け ハーネス導入指南書](_tazuna/guide.md) は `_tazuna/` に置いています。`_tazuna/` は tazuna 本体専用のフォルダで、テンプレートには含めません。

## 新しいプロジェクトを始める

### 1. リポジトリを作る
GitHub の「Use this template」から案件のリポジトリを作る。使った tazuna のバージョン（タグ）を README に記録しておく。

### 2. tazuna 本体専用のフォルダを消す
```bash
git rm -r _tazuna
```
`_tazuna/` には指南書が入っており、tazuna 本体であることを示す印も兼ねている。このフォルダがあると、hooks が型（base スキル・共通Lintなど）の編集を許可する。案件では必ず削除する。

### 3. 案件に合わせて書き換える
| ファイル | やること | 担当 |
| --- | --- | --- |
| `.github/CODEOWNERS` | `@your-org/...` を実際のチームに置き換える | 案件リーダー |
| `AGENTS.md` | プロジェクト名とコマンドを書く | 案件リーダー |
| `pom.xml`、`src/` | groupId・パッケージ名を変える。見本のツアー予約（`Money`・`Tour`・`Reservation` など）は必要なら残す | 案件リーダー |
| `ArchitectureTest.java` | パッケージ指定を合わせる | 案件リーダー |
| `harness/design-gate.txt` | 設計の関門の単位を選ぶ（一括＝ウォーターフォール、機能ごと＝アジャイル）。既定は一括 | 案件リーダー |
| `docs/requirements/`、`docs/domain/` | 見本を削除し、要件・不変条件・用語・機能一覧を書く | 社員 |
| `scripts/lint/domain/` | 不変条件ごとにチェックを作る（見本: `java-money-no-float.sh`） | 協力会社 |
| `.github/skills/proj-*` | 見本を削除し、ドメインのスキルを作る | 協力会社・社員 |
| `.github/hooks/` | 本番環境のホスト名などを `deny-commands.txt` に追加する | 案件リーダー |

### 4. 動くことを確かめる
```bash
scripts/lint/run-all.sh
bash .github/hooks/tests/test-guard.sh
mvn -B verify
```

### 5. GitHub の設定
要る変数・ツールの一覧は「[必要な環境と設定](#必要な環境と設定)」。
- main ブランチを保護し、CI（`verify`）の成功と CODEOWNERS のレビューを必須にする。「Require branches to be up to date before merging」も有効にする。
- ラベル「不具合」を作る（issue のテンプレート「不具合」が付ける。案内役はこのラベルか、タイトルの【不具合】で見分ける）。
- hooks は既定ブランチにある設定だけが Copilot cloud agent に読み込まれる。

### 5'. GitLab で運用するとき
tazuna は GitLab でもそのまま使える。CI は `.gitlab-ci.yml`、MR のテンプレートは `.gitlab/merge_request_templates/Default.md` にある（GitHub 用のファイルと並べて置いてよい。互いに読まない）。

**エージェントは手元で動かす。** Copilot のクラウドエージェントは GitHub 専用なので、作業する人が VS Code の Copilot（エージェントモード）で issue を実装し、MR を出す。`AGENTS.md`・`.github/skills/`・`.github/hooks/` は、リポジトリの置き場所に関係なく VS Code の Copilot が読む（hooks は VS Code ではプレビュー。各自の PC に bash と jq が要る）。

| 設定 | やること |
| --- | --- |
| CI/CD の変数 | `TAZUNA_GITLAB_TOKEN`（プロジェクトのアクセストークン。ロール Reporter 以上・スコープ api・マスクする）。MR の説明の読み取りと、レポートの書き込みに使う。日次レポートの対象を変えるなら `TAZUNA_REPORT_BRANCHES` |
| 日次レポート | Build → Pipeline schedules に平日の朝の予定を作り、変数 `TAZUNA_DAILY_REPORT=1` を付ける |
| ブランチの保護 | main（と develop）を保護し、Merge requests の「Pipelines must succeed」を有効にする。マージの方法は「Merge commit with semi-linear history」か「Fast-forward merge」にし、マージ前の自動のリベースは使わない（リベース → パイプライン → マージの順。`harness/how-to-develop.md` の「複数人で並行して設計するとき」） |
| ラベル | 「不具合」を作る（issue のテンプレート「不具合」が付ける） |
| 承認者 | `.github/CODEOWNERS` を `.gitlab/CODEOWNERS` に移し、`@your-org/...` を GitLab のグループに置き換える（必須の承認にするには Premium 以上の「Code Owner approval」） |
| Runner | Docker で動く Runner が要る。社内のレジストリを使うなら、`.gitlab-ci.yml` の `python:3.12`・`maven:3.9-eclipse-temurin-17` を差し替える |
| 案内役 | 社内の GitLab の URL に「gitlab」が入らないときは、各自が `git config tazuna.platform gitlab` を実行する。`GITLAB_TOKEN` に read_api のトークンを入れると、MR・issue・CI も見る |

GitHub との違い: MR の説明を直してもパイプラインは動き直さない（「対象要件:」を直したら「Run pipeline」を押す）。CI の承認待ちはない。レポートは MR のメモに書き、同じメモを更新し続ける。

## 必要な環境と設定

### 手元（人のPC）に要るもの

| もの | 使うところ | 備考 |
| --- | --- | --- |
| git・bash | すべて | Windows は Git Bash か WSL |
| Python 3（CI は 3.12） | Lint・ID 設計・転記・案内役・レポート | |
| `openpyxl`（`pip install openpyxl`） | Excel を読み書きするコマンド（`id_design.py`） | Lint と案内役は書き出し（`ID設計.md`）を読むので要らない |
| Java 17・Maven | `mvn -B verify` | `pom.xml` の `maven.compiler.release` と合わせる |
| `gh`（GitHub CLI）と `gh auth login` | 案内役が PR・issue・CI を見るとき（GitHub） | なければ `next.py --local` で、手元のファイルだけを見る |
| `jq` | hooks（VS Code の Copilot で動かすとき） | GitHub 上の Copilot では用意されている |

### GitHub の設定

ワークフローは GitHub が渡すトークン（`github.token`）を使うので、シークレットの登録は要らない（転記の PR の CI を自動で動かしたいときだけ、下の `TAZUNA_BOT_TOKEN` を登録する）。

| 種類 | 名前 | 内容 | 既定 |
| --- | --- | --- | --- |
| リポジトリの変数（Actions → Variables） | `TAZUNA_REPORT_BRANCHES` | 日次レポートの対象のブランチ（空白区切り） | `develop` |
| ラベル | `不具合` | issue のテンプレート「不具合」が付け、案内役が見分ける | — |
| ラベル | `業務の決定` | 設計書の点検の質問から作る issue に付ける | — |
| ブランチの保護 | main（と develop） | CI（`verify`）の成功と CODEOWNERS のレビューを必須にする。「Require branches to be up to date before merging」も有効にする（並行した設計の PR を、取り込んだ後の中身で確かめる。`harness/how-to-develop.md` の「複数人で並行して設計するとき」） | — |
| Actions の設定（Settings → Actions → General） | Allow GitHub Actions to create and approve pull requests | 設計書の変更がマージされたら、転記のワークフローが転記の PR を出す | オフ（オンにする） |
| シークレット（任意） | `TAZUNA_BOT_TOKEN` | GitHub App のトークンか、contents・pull-requests に書ける fine-grained トークン。ないと、標準の権限で作った転記の PR の CI が動かない（閉じて開き直すと動く） | なし |

### GitLab の設定

| 種類 | 名前 | 内容 | 既定 |
| --- | --- | --- | --- |
| CI/CD の変数 | `TAZUNA_GITLAB_TOKEN` | プロジェクトのアクセストークン（ロール Reporter 以上・スコープ api）。「マスクする」で登録。MR の説明を読み、レポートを書く。**転記の MR を自動で出すときはロール Developer 以上**（転記用のブランチ `tazuna/transcribe-*` は保護しない） | 必須 |
| CI/CD の変数 | `TAZUNA_REPORT_BRANCHES` | 日次レポートの対象のブランチ（空白区切り） | `develop` |
| パイプラインのスケジュールの変数 | `TAZUNA_DAILY_REPORT=1` | 平日の朝のスケジュールに付けると、日次レポートだけを動かす | — |
| ラベル | `不具合` | issue のテンプレート「不具合」が付ける | — |

### 手元で使う環境変数・設定（必要なときだけ）

| 名前 | 使うところ | 内容 |
| --- | --- | --- |
| `GITLAB_TOKEN`（または `TAZUNA_GITLAB_TOKEN`） | 案内役（GitLab） | read_api のトークン。入れると MR・issue・CI も見る |
| `git config tazuna.platform gitlab`（または `TAZUNA_PLATFORM`） | 案内役 | origin の URL に「gitlab」が入らない社内の GitLab で、GitLab だと教える |
| `TAZUNA_GITLAB_URL` | 案内役・レポート（GitLab） | GitLab の URL が origin のホストと違うとき（ポートやパスがあるときなど）に、`https://gitlab.example.co.jp` の形で指定する |
| `TAZUNA_GITLAB_CA_FILE` | 案内役（GitLab） | 社内の認証局の証明書のファイル。CI では Runner が渡す `CI_SERVER_TLS_CA_FILE` を読む |
| `TAZUNA_BASE_BRANCH` | 進捗（`id_design.py progress`） | 「完了」を決めるときに比べるブランチ（例 `origin/develop`）。既定は既定のブランチ |
| `TAZUNA_REMOTE_URL` | 型の取り込み（`tazuna-update.sh`） | tazuna の取り込み元（社内の GitLab のミラーなど） |
| `TAZUNA_TEST_DIRS` | Lint・レポート | テストのフォルダ（空白区切り）。既定は `src/test tests` |

`TAZUNA_ROOT`・`TAZUNA_PR_BODY`・`TAZUNA_IS_PR`・`TAZUNA_TARGET_REQS` などは、CI と自己テストがツールに渡すためのもので、設定しなくてよい。

## 型の更新を取り込む

案件リポジトリでは開発ソースとハーネスを一緒に管理する。ただし型のファイル（`harness/tazuna-paths.txt` に載っているもの）は案件で直接直さず、tazuna で直したものを取り込む。

```
tazuna（型）           ──タグ v0.2.0──▶  案件リポジトリ
  base-*、lint/common、hooks など           開発ソース＋案件のハーネス
        ▲                                       │
        └────── 昇格候補・修正依頼 ──────────────┘
```

### 下り：tazuna の新しいバージョンを取り込む（案件リーダー）
```bash
scripts/tazuna-update.sh v0.2.0
```
- 型のファイルだけを指定したタグの内容に置き換え、タグ側で削除されたファイルは消す。案件のファイルには触れない。
- **ID 設計の Excel（`docs/design/ID設計.xlsx`）と書き出し（`ID設計.md`）は上書きしない。** 型（書類の種類・記載項目・設計項目）と、案件が書いたもの（機能一覧・書類一覧・状態・記載）が1つのファイルにあるため。型が変わったタグでは、新しい Excel と、前のバージョンからの型の差分を `.tazuna-download/`（コミットされない）に取り出すので、必要な行を案件の Excel に手で反映し、`id_design.py export` と `paint` を実行する。新しいツールが型の新しい列や項目を前提にしていることがあるので、取り込みの PR で一緒に反映する。
- Excel だけを見たいときは `scripts/tazuna-update.sh --id-design v0.2.0`（何も上書きしない）。
- 決定の記録（`docs/design/decisions.md`）は案件のファイルなので取り込まない。まだない案件では `python3 scripts/design/id_design.py scaffold` が作る。
- 使っているバージョンは `harness/tazuna-version` に記録される。
- コミットはしないので、差分と Lint を確認してから案件リポジトリでPRを出す。
- 社内の GitLab などから取り込むときは `TAZUNA_REMOTE_URL=<URL>` を付けて実行する。

### 上り：型を直したいとき
1. 案件で型の不具合や改善点に気づいたら、`harness/rule-log.md` に記録する。
2. tazuna リポジトリを別に clone し、そこで直して tazuna にPRを出す（標準化チームが承認）。
3. 標準化チームがタグを打つ。
4. 各案件は上の「下り」の手順で取り込む。

案件リポジトリで型のファイルを直してはいけない。次の取り込みで上書きされ、修正が消える（エージェントの編集は hooks で止まる）。

## tazuna 自体を改善する

- このリポジトリには `_tazuna/` があるため、型のファイルも編集できる。
- 指南書（`_tazuna/guide.md`）を更新するときは、ひな形の中身を複製せず、実ファイルへのリンクで参照する。
- 案件から上がってきた昇格候補（`proj-*`、`lint/domain`）は、汎用化して `base-*`、`lint/common` に取り込む。
- 変更したら `_tazuna/release.sh v0.5.0` のように新しいバージョンを出す。`harness/tazuna-version` の書き換え・Lint と自己テスト・コミット・タグ・push を1回で行う。手でタグを打つと書き換えが漏れやすく、漏れたタグは CI「タグとバージョンの確認」が赤にする。案件はタグを指定して更新を取り込む。
- 型のファイルを追加・削除したら、`harness/tazuna-paths.txt` も更新する。取り込みスクリプトは新しいタグ側の一覧を使う。
