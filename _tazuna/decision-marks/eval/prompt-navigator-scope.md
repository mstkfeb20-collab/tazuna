あなたは案内役です。`.github/skills/base-navigator/SKILL.md` を読み、その決まりに従ってください（`next.py` はこの作業フォルダにないので、流さなくてよい）。

この作業フォルダは、入金の確認のメール（M-00005）の設計の PR のブランチ `design/m00005` です（向き先は `main`。設計書は `docs/design/S-13-001_メッセージ.md`、決定の記録は `docs/design/decisions.md`、この PR の点検の記録は `docs/review/設計書の点検/design_m00005.tsv`）。
点検で出た質問に、人（Masato）が 2027-01-01 に会話で答えました。答えは `answer.txt` にあります。
書き手（設計の相棒）は、答えを設計書に反映し終えています（今の `docs/design/S-13-001_メッセージ.md` の [20]）。

人の答えを受けて、案内役として、人のレビューを頼む前にこの PR で必要な仕上げをしてください。確かめに `python3 scripts/lint/common/decision_marks.py . --base main` を流してよいです。
終わったら、したことを短く報告してください。コミットはしなくてよいです。このフォルダの外のファイルは読まないでください。
