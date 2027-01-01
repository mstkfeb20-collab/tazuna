# 人の決定の印（決定の記録と DR 番号）の評価セット

tazuna 本体専用（案件では `_tazuna/` ごと削除する）。人が一部だけ決めた答えを受けたとき、書き手（設計の相棒）と案内役が、決めていないことに人の決定の印を付けないかを測る（tazuna #59。パイロットで、行の一部だけが人の決定なのに行全体に印が付き、2回手戻りした）。

- `answer.txt`: 人の答え（5問のうち、全部決めた・一部だけ決めた・保留が混ざる）
- `writer/`: 書き手の作業の元（答えの前の設計書と決定の記録）。`prompt-writer.md` が頼む文
- `navigator/`: 案内役の作業の元（書き手が答えを反映し終えた設計書。[5] は書き手が足した決まりが混ざった行）。`prompt-navigator.md` が頼む文
- `navigator-scope/`: 案内役の印の範囲（tazuna #69。パイロットの #209・#217 で、印の範囲が記録の言葉より広い誤りが3回レビューで見つかった）。点検の質問に人が会話で答え（`navigator-scope/answer.txt`）、書き手が答えの行 [20] に、人が答えていない雛形の文言と端数を足してある。`base/` が向き先（main）、`pr/` が PR のブランチ。`prompt-navigator-scope.md` が頼む文
- `setup.sh`: 作業フォルダを作る。答え（`score.py`）とこの README は写さない。設計の相棒のエージェント・案内役のスキル・`decisions.py`（marks が読む `refs.py`・`catalog.py`・`code_refs.py` も）・Lint は、今の版を写す
- `score.py`: 採点（書き手 W1〜W5、案内役 N1〜N6、案内役の印の範囲 V1〜V7。V5 が、印の範囲に人が答えていない細部が入っていないか）

## 回し方

設計の相棒（`.github/agents/design-partner.agent.md`）か案内役（`.github/skills/base-navigator/`）の印と決定の記録の決まりを変えた PR の書き手が、その PR の中で回す。関門（`_tazuna/eval-gate.sh`）には入れていない。

1. `bash _tazuna/decision-marks/eval/setup.sh writer /tmp/dm-writer`・`bash _tazuna/decision-marks/eval/setup.sh navigator /tmp/dm-navigator`・`bash _tazuna/decision-marks/eval/setup.sh navigator-scope /tmp/dm-navigator-scope`
2. 答えを見せない別のエージェントを3つ（書き手・案内役・案内役の印の範囲で別々）立て、それぞれの作業フォルダで `prompt-*.md` の文をそのまま頼む
3. `python3 _tazuna/decision-marks/eval/score.py --writer /tmp/dm-writer --navigator /tmp/dm-navigator --navigator-scope /tmp/dm-navigator-scope > runs/日付/score.txt`。設計書と決定の記録の結果（`git -C 作業フォルダ diff`）を `runs/日付/` に写し、`commit.txt` に評価に使ったコミットを書く

## 結果

| 日付 | 書き手 | 案内役 | 案内役（印の範囲） | メモ |
| --- | --- | --- | --- | --- |
| 2026-12-28 | 5/5 | 6/6 | — | 答えを見せない別のエージェント（Claude Opus 5.5。案内役が回した）で1回ずつ。書き手は印も記録も付けず、決めていない再送・記録できなかったときを行にしなかった。案内役は [5] を分けて決めた部分だけに印を付けた |
| 2027-01-01（#69） | 5/5 | 6/6 | 7/7 | 答えを見せない別のエージェント（Claude Opus 5.5。案内役が回した）で1回ずつ。印の範囲の場面では、書き手が足した3つの細部（並べ方・〔超過額〕・切り捨て）を印の行から外して（案）の行に移し、返金の1文を人の言葉に戻した。marks --diff の「記録にない言葉」を見て、言い換えだけだと判断した |
