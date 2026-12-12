---
name: base-harness-improvement
description: エージェントが同じミスを繰り返したとき、または月次の見直しでハーネスを直すときに使う。ミスを設計・Lint・検証・文章のどの層で防ぐかを決め、実装する手順。
---

# ハーネスの直し方

ミスが起きたら、文章のルールを足す前に「破れない場所」で防げないかを考える。

## 1. 防ぐ層を決める

上から順に検討し、最初に「できる」となった層で防ぐ。

| 順 | 層 | 問い | 置き場所 |
| --- | --- | --- | --- |
| 1 | 設計 | 型やAPIを変えて、そのミスを書けなくできるか | `src/main/java` |
| 2 | Lint | 成果物を機械的に検査して検出できるか | `scripts/lint/domain/`、ArchUnit |
| 3 | 実行検証 | 動かして確かめれば、エージェント自身が気づけるか | `tests/`、`src/test` |
| 4 | 文章 | 判断が必要で、上のどれでも無理か | `docs/`、`.github/skills/proj-*` |

エージェントの**行為**（本番接続、強制push、テスト削除など）は、この表とは別に `.github/hooks/` で止める。

## 2. Lint を作るときの決まり

- `scripts/lint/domain/<名前>.sh` を置けば `run-all.sh` から自動で実行される。時間がかかるものは `<名前>.slow.sh` にする。
- `scripts/lint/lib.sh` の `lint_error` を使い、**内容・理由・修正・参照**を必ず書く。エージェントはこのメッセージだけを見て直す。

```bash
lint_error "INV-003" "src/main/java/...:42" \
  "何がダメか" "なぜダメか" "どう直すか" "docs/domain/invariants.md#INV-003"
```

- 新しいLintを入れたら、既存コードに残っている同じパターンも直す。古い書き方が残っていると、エージェントがそれを手本にする。

## 直す場所を見分ける（案件か型か）

直すファイルが案件のもの（`scripts/lint/domain/`・`proj-*` スキル・設計書・不変条件・コード）なら、この案件で直す。
型（tazuna）のもの（`base-*` スキル・`.github/agents/`・共通の Lint `scripts/lint/common/`・転記やレポートの `scripts/design/`・`scripts/report/`・CI・hooks）なら、**案件では直さない**（保護されていて直せない）。`harness/rule-log.md` に「直す場所: 型」で書き、標準化チームに渡す:

1. `python3 scripts/report/next.py --issue 型へ` で、まだ渡していない「型」の行をまとめた issue の下書きを作る（案件名・tazuna の版・内容・原因・防ぐ層の案）。
2. 人が tazuna のリポジトリに issue を作る（案件のエージェントは tazuna に書き込めない）。
3. rule-log のその行の「対応」に「標準化チームへ: <issue の URL>」と書く。直った版を取り込んだら「tazuna vX.Y.Z: 直したファイル」に書き換える。

直るまでは、案件の中で回避する（PR に書く、人が確かめる、案件の Lint で仮に止める など）。

## 3. 記録する

- `harness/rule-log.md` の「対応」に、作ったLintやテストのパスを書く。
- 不変条件に関わるものは `docs/domain/invariants.md` の「防ぐ層」「担保」を更新するよう、承認者（社員）に依頼する。

## 4. 型への昇格を提案する

他の案件でも使えそうなもの（`proj-*` スキル、`lint/domain` のチェック）は、月次の見直しで標準化チームに昇格候補として提案する。
