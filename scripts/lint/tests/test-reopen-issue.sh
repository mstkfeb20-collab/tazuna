#!/usr/bin/env bash
# scripts/report/reopen_issue.py が、PR のマージで閉じた issue を開き直すかを正しく決めるかを確かめる（tazuna #71）。
set -u
cd "$(dirname "$0")/../../.." || exit 2
python3 - <<'PY'
import sys
sys.path.insert(0, "scripts/report")
from reopen_issue import closes_issue, decide

R = "o/r"
def ev(typename="PullRequest", merged=True, body="", number=10):
    c = {"__typename": typename}
    if typename == "PullRequest":
        c.update(number=number, merged=merged, body=body)
    return {"data": {"repository": {"issue": {"timelineItems": {"nodes": [{"closer": c}]}}}}}

cases = [
    ("Fixes の行があれば閉じたまま", decide(ev(body="説明\n\n- Fixes #195"), 195, R)[0], "keep"),
    ("Closes: でも閉じたまま", decide(ev(body="Closes: #195"), 195, R)[0], "keep"),
    ("resolved・大文字でも閉じたまま", decide(ev(body="RESOLVED #195"), 195, R)[0], "keep"),
    ("owner/repo#n でも閉じたまま", decide(ev(body="fixes o/r#195"), 195, R)[0], "keep"),
    ("URL でも閉じたまま", decide(ev(body="Fixes https://github.com/o/r/issues/195"), 195, R)[0], "keep"),
    ("本文に書き方がなければ開き直す", decide(ev(body="- #195 の一部（画面）。残りは #195 で続ける"), 195, R)[0], "reopen"),
    ("別の issue の Fixes では開き直す", decide(ev(body="Fixes #19"), 195, R)[0], "reopen"),
    ("番号の続き（#1950）では開き直す", decide(ev(body="Fixes #1950"), 195, R)[0], "reopen"),
    ("ほかのリポジトリの同じ番号では開き直す", decide(ev(body="Fixes x/y#195"), 195, R)[0], "reopen"),
    ("語の途中（prefixes）では開き直す", decide(ev(body="prefixes #195"), 195, R)[0], "reopen"),
    ("本文が空なら開き直す", decide(ev(body=None), 195, R)[0], "reopen"),
    ("手で閉じた（closer なし）は閉じたまま", decide({"data": {"repository": {"issue": {"timelineItems": {"nodes": [{"closer": None}]}}}}}, 195, R)[0], "keep"),
    ("コミットで閉じたものは閉じたまま", decide(ev(typename="Commit"), 195, R)[0], "keep"),
    ("マージしていない PR は閉じたまま", decide(ev(merged=False), 195, R)[0], "keep"),
    ("答えが壊れていれば閉じたまま", decide({}, 195, R)[0], "keep"),
    ("開き直しのコメントに PR の番号", "#10" in decide(ev(), 195, R)[1], True),
]
fail = 0
for name, got, want in cases:
    if got != want:
        fail += 1
        print("NG: %s: 期待 %s / 実際 %s" % (name, want, got))
print("reopen-issue: %d 件成功 / %d 件失敗" % (len(cases) - fail, fail))
sys.exit(1 if fail else 0)
PY
