# ルール違反の記録

レビューで指摘した人が1行ずつ追記する。月に1回、案件リーダーが見返してハーネスを直す（`harness/GUIDE.md#月次の見直し`）。

- 防ぐ層: `設計`／`Lint`／`テスト`／`実行検証`／`文章`／`hooks` のどれか（`scripts/lint/common/rule-log-format.sh` が検査する）
- 直す場所: `案件`（案件のファイルで直せる。`scripts/lint/domain/`・`proj-*` スキル・設計書・不変条件・コード）／`型`（tazuna のファイル。`base-*` スキル・共通の Lint・転記・レポート・CI・hooks。案件では直さず、標準化チームに渡す）
- 対応: 作ったLint・テスト・変えた設計のパス。型の行は、渡したら「標準化チームへ: <tazuna の issue の URL>」、直った版を取り込んだら「tazuna vX.Y.Z: 直したファイル」

| 日付 | 内容 | 原因 | 防ぐ層 | 直す場所 | 対応 | 記録者 |
| --- | --- | --- | --- | --- | --- | --- |
| 2026-11-21 | （見本）金額を double で計算していた | 不変条件が文章にしかなかった | Lint | 案件 | scripts/lint/domain/java-money-no-float.sh を追加 | tazuna |
