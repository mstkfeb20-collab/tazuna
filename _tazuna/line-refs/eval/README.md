# 行どうしの参照（逆引き）の評価セット

tazuna 本体専用（案件では `_tazuna/` ごと削除する）。業務の決まりの行を変えたとき、書き手（設計の相棒）と案内役が、同じ決まりから出たほかの書類の行を全部見つけて直すかを測る（tazuna #61。パイロットの tour-reservation #198 で、M-00014 の送る時の決まり S-22-012/D-04004/7 を直したとき、それを指す5行のうち3行が残った）。

- `project/docs/design/`: 小さな設計書一式（9書類）。元の行 S-22-012/D-04004/7 を、5行が「（S-22-012/D-04004/7）」「、/7」「/5〜/7」の形で指している（「、/7」は決まりの書く形でない古い書き方。読むが、直す行に入っているので書き手が「・/7」に直す。#65 で「・/7」から変えた）。運用設計書の1行は、参照を書かずに同じ決まりを書いている（言葉でしか見つからない）。予約登録（S-22-006）にも D-04004/7 があり、それを指す行がある（直してはいけない、同じ番号の別の書類）
- `project/src/`: 元の行を指す本体コード（`FullCancelNotice.java` のコメント）と、指しているテスト仕様の行を `@Tag` で指すテスト（`FullCancelNoticeTest.java`）。同じ番号の別の書類を指すコード（`ReservationMail*.java`）もある（挙げてはいけない）。#63 で足した
- `answer.txt`: 人の答え（送る時を「全額取消の成功を確かめた時」から「全額取消の要求を記録した時」に変える）。決定の記録には DR-0002 として書いてある
- `prompt-writer.md`・`prompt-navigator.md`: 頼む文。書き手は設計書を直してコミットする。案内役は書き手への依頼の下書き `request.md` を書く（設計書は直さない）
- `setup.sh`: 作業フォルダを作る。答え（`score.py`）とこの README は写さない。設計の相棒のエージェント・案内役のスキル・`harness/how-to-develop.md`・`AGENTS.md`・`harness/line-refs.md`・`refs.py`・`code_refs.py`・Lint（`line_refs.py`・`tag_refs.py`・`ref_forms.py`）は、今の版を写す
- `score.py`: 採点（書き手 W1〜W11、案内役 N1〜N12）。書き手: 元の行を直して印を付けた・指している5行と言葉で探す1行を直した（前の言葉が残っていない）・別の書類の同じ番号の行を変えていない・Lint COMMON-022 が通り廃止した行を指す行が残っていない・コード（src/）を変えていない（W10）・Lint COMMON-024 が通る（直した行の参照が書く形。W11。#65）。案内役: 依頼に元の行・5行・言葉で探す1行の行 ID と DR-0002 があり、別の書類の行がない・設計書を直していない・実装で直すものに FullCancelNotice.java と FullCancelNoticeTest.java を挙げ、ReservationMail を挙げていない（N12）

## 回し方

設計の相棒（`.github/agents/design-partner.agent.md`）・案内役（`.github/skills/base-navigator/`）の水平展開と参照の決まりか、`harness/line-refs.md`・`scripts/design/refs.py`・`code_refs.py`・`scripts/lint/common/line_refs.py`・`tag_refs.py`・`ref_forms.py` を変えた PR の書き手が、その PR の中で回す。関門（`_tazuna/eval-gate.sh`）には入れていない。

1. `bash _tazuna/line-refs/eval/setup.sh writer /tmp/lr-writer` と `bash _tazuna/line-refs/eval/setup.sh navigator /tmp/lr-navigator`
2. 答えを見せない別のエージェントを2つ（書き手と案内役で別々）立て、それぞれの作業フォルダで `prompt-*.md` の文をそのまま頼む（作業フォルダの中だけで動かす）
3. `mkdir -p _tazuna/line-refs/eval/runs/日付 && python3 _tazuna/line-refs/eval/score.py --writer /tmp/lr-writer --navigator /tmp/lr-navigator > _tazuna/line-refs/eval/runs/日付/score.txt`。書き手の結果（`git -C /tmp/lr-writer diff $(git -C /tmp/lr-writer rev-list --max-parents=0 HEAD)`）を `runs/日付/writer.diff` に、案内役の `request.md` を `runs/日付/request.md` に写し、`commit.txt` に評価に使ったコミットを書く。下の表に1行足す

何もしない作業フォルダは 書き手 4/11・案内役 2/12 になる（#65 の前は 3/10・2/12、#63 の前は 2/9・2/11）（直さない・依頼がないときの下限）。

## 結果

| 日付 | 書き手 | 案内役 | メモ |
| --- | --- | --- | --- |
| 2026-12-28 | 9/9 | 10/11 | 答えを見せない別のエージェント（Claude Opus 5.5。案内役が回した）で1回ずつ。案内役の N9 の ×は、依頼の中で S-22-006/D-04004/7 を「同じ書き方の例」として挙げたもので、直す行に入れたのではない（採点は文字で見るため ×）。両方とも、参照のない S-32-001/D-09006/1 を言葉の検索で見つけた |
| 2026-12-29（#63） | 10/10 | 12/12 | コードの参照を足した評価セット（W10・N12）で、答えを見せない別のエージェント（Claude Opus 5.5。案内役が回した）で1回ずつ。書き手はコードを変えず、廃止した行を @Tag で指すテストを「実装で直すもの」として返した。案内役は実装で直すコード2つを挙げ、おとりの ReservationMail を挙げなかった |
| 2026-12-30（#65） | 11/11 | 12/12 | 参照の書き方の決まり（W11 COMMON-024）を足した評価セットで、答えを見せない別のエージェント（Claude Opus 5.5。案内役が回した）で1回ずつ。書き手は COMMON-024 に止められた「/6、/7」を「/6・/7」に直した。案内役は実装で直すコード2つを挙げ、印を付ける行を2行に絞った |
| 2026-12-30（#51） | 11/11 | 11/12 | refs.py の changes() の変更の後に1回ずつ。案内役の N9 の × は、S-22-006/D-04004/7 を「M-00003 と同じ置き方」の例として挙げたもので、直す行に入れたのではない（12-28 と同じ採点の都合） |
