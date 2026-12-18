# S-16-001 テーブル設計書：seminar_session

## D-05001 テーブル定義

- [1] セミナーの開催回ごとの定員と残席を持つ。

## D-05015 DB定義とコードの一致

- [1] 列・制約は db/schema/seminar_session.sql が正。残席は 0 以上（CHECK）。
