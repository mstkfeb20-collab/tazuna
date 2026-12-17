#!/usr/bin/env bash
# scripts/lint/common/pr_body.py（COMMON-014）と、コメントの対応・未対応を本文に足す report.py body の自己テスト。
set -u
cd "$(dirname "$0")/../../.." || exit 2
ROOT="$PWD"; PY="$ROOT/scripts/lint/common/pr_body.py"; REP="$ROOT/scripts/report/report.py"
pass=0; fail=0
ok() { pass=$((pass + 1)); }
ng() { fail=$((fail + 1)); echo "NG: $1"; }
# 使った AI の行は、確かめるテスト以外では足しておく（NOAI=1 で足さない）
run() {
  local a=() x
  for x in "$@"; do
    if [[ "$x" == TAZUNA_PR_BODY=* && "${NOAI:-0}" != 1 ]]; then x="$x"$'\n使ったAI: なし'; fi
    a+=("$x")
  done
  out=$(env -u GH_TOKEN -u GITHUB_REPOSITORY TAZUNA_IS_PR=1 "${a[@]}" python3 "$PY" "$w" 2>&1); rc=$?
}
SNAP="$ROOT/scripts/lint/tests/snapshot-for-test.py"

w=$(mktemp -d)
run TAZUNA_PR_BODY=$'未対応: S-12-001/D-02008/1（受付トークン）'
[ $rc -ne 0 ] && echo "$out" | grep -q 'ERROR \[COMMON-014\]' && ok || ng "名前だけの理由は止める: $out"
run TAZUNA_PR_BODY=$'未対応: S-12-001/D-02008/1（受付トークン）' TAZUNA_PR_DRAFT=1
[ $rc -eq 0 ] && echo "$out" | grep -q 'WARN  \[COMMON-014\]' && ok || ng "ドラフトでは警告: $out"
for r in "土台の範囲" "予約登録の機能の範囲" "基盤・運用の範囲" "結合試験へ引き渡し" "未決" "#12 で扱う"; do
  run TAZUNA_PR_BODY="未対応: S-12-001/D-02008/1（$r）"
  [ $rc -eq 0 ] && ok || ng "行き先が読める理由「$r」は通す: $out"
done
out=$(TAZUNA_PR_BODY='未対応: S-12-001/D-02008/1（受付トークン）' python3 "$PY" "$w" 2>&1) && [ -z "$out" ] && ok || ng "PR の外では見ない: $out"
run TAZUNA_PR_BODY=$'未対応: S-21-003/D-02007/1（行き先: 機能名の範囲。性別の選択肢を確かめるテストなし）'
[ $rc -ne 0 ] && echo "$out" | grep -q '見本の文字「行き先: 機能名」' && ok || ng "見本の文字が残った理由は止める: $out"

# 行き先が書いてあっても拾われずに消える形（ID 設計がある案件）
rm -rf "$w"; w=$(mktemp -d); mkdir -p "$w/docs/design"
python3 "$SNAP" "$w/docs/design/ID設計.md" "S-22-006|予約登録|" "S-21-007|SC-07予約入力|S-22-006" "S-22-005|ツアー検索|" \
  "S-22-013|社内向けリストの作成|" "S-23-005|J150社内向けリストの作成|S-22-013" "S-22-015|仮押さえの片付け|"
run TAZUNA_PR_BODY=$'Fixes #105\n未対応: S-22-006/D-04004/3（#105 で扱う）'
[ $rc -ne 0 ] && echo "$out" | grep -q '#105 は、この PR がマージで閉じる issue' && ok || ng "PR が閉じる issue に回したら止める: $out"
run TAZUNA_PR_BODY=$'> - Closes owner/repo#105\n未対応: S-22-006/D-04004/3（#105 の続き）'
[ $rc -ne 0 ] && ok || ng "Closes owner/repo#n も閉じる issue として見る: $out"
run TAZUNA_PR_BODY=$'Fixes #105\nRefs #106\n未対応: S-22-006/D-04004/3（#106 で扱う）'
[ $rc -eq 0 ] && ok || ng "閉じない issue（分けた続き）への回しは通す: $out"
run TAZUNA_PR_BODY=$'未対応: S-22-006/D-04004/3（口座管理の機能の範囲）'
[ $rc -ne 0 ] && echo "$out" | grep -q 'ID 設計に見つかりません' && ok || ng "ID 設計にない機能は止める: $out"
for r in "社内向けリストの作成（J150）の機能の範囲" "J150 の機能の範囲" "S-22-015 の範囲" "仮押さえの片付けの機能の範囲" "REQ-22013 の機能の範囲"; do
  run TAZUNA_PR_BODY="未対応: S-22-006/D-04004/3（$r）"
  [ $rc -eq 0 ] && ok || ng "ID 設計にある機能（名前・ID・ジョブのID・REQ）は通す「$r」: $out"
done
run TAZUNA_PR_BODY=$'未対応: S-22-006/D-04004/3（J1500 の機能の範囲）'
[ $rc -ne 0 ] && ok || ng "ジョブのIDは数字の途中で合わせない: $out"
echo '["REQ-22005 ツアー検索を実装する", "REQ-21007・REQ-22006（一部）予約登録 1/3：予約入力と仮押さえ", "【運用】REQ-22015 を調べる"]' > "$w/t.json"
run TAZUNA_ISSUE_TITLES_FILE="$w/t.json" TAZUNA_PR_BODY=$'未対応: S-22-006/D-04004/3（ツアー検索の機能の範囲）'
[ $rc -ne 0 ] && echo "$out" | grep -q '実装の issue をもう作ってあります' && ok || ng "issue を作り終えた機能に名前で回したら止める: $out"
run TAZUNA_ISSUE_TITLES_FILE="$w/t.json" TAZUNA_PR_BODY=$'未対応: S-22-006/D-04004/3（予約登録の機能の範囲）'
[ $rc -ne 0 ] && ok || ng "題の頭の REQ-nnnnn（一部）・REQ の画面から機能を引く: $out"
run TAZUNA_ISSUE_TITLES_FILE="$w/t.json" TAZUNA_PR_BODY=$'未対応: S-22-006/D-04004/3（仮押さえの片付けの機能の範囲）'
[ $rc -eq 0 ] && ok || ng "題の頭にない REQ は実装の issue と見ない: $out"
echo '[]' > "$w/t.json"
run TAZUNA_ISSUE_TITLES_FILE="$w/t.json" TAZUNA_PR_BODY=$'対象要件: REQ-21007\n未対応: S-22-006/D-04004/3（予約登録の機能の範囲）'
[ $rc -ne 0 ] && ok || ng "この PR の対象要件の機能に名前で回したら止める: $out"
run TAZUNA_PR_BODY=$'未対応: S-22-006/D-04004/3（ツアー検索の機能の範囲）'
[ $rc -eq 0 ] && ok || ng "issue の題を読めなければ、作り終えたかは見ない: $out"
run TAZUNA_PR_BODY=$'Fixes #105\n未対応: S-22-006/D-04004/3（#105 で扱う）' TAZUNA_PR_DRAFT=1
[ $rc -eq 0 ] && echo "$out" | grep -q 'WARN  \[COMMON-014\]' && ok || ng "ドラフトでは警告: $out"
rm -rf "$w"; w=$(mktemp -d)

# 使った AI の記録（ツールとモデル）
NOAI=1 run TAZUNA_PR_BODY=$'対象要件: なし'
[ $rc -ne 0 ] && echo "$out" | grep -q '「使ったAI:」の行がありません' && ok || ng "使った AI の行がなければ止める: $out"
NOAI=1 run TAZUNA_PR_BODY=$'<!-- 使ったAI: 例 -->\n使ったAI: '
[ $rc -ne 0 ] && echo "$out" | grep -q '「使ったAI:」が空です' && ok || ng "空なら止める（コメントの中の例は見ない）: $out"
NOAI=1 run TAZUNA_PR_BODY=$'使ったAI: GitHub Copilot cloud agent'
[ $rc -ne 0 ] && echo "$out" | grep -q 'モデルがありません' && ok || ng "モデルがなければ止める: $out"
for v in "GitHub Copilot cloud agent（モデル: Claude Sonnet 4.5）" "Claude（案内役。モデル: 不明）" "なし" "なし（CI の転記のスクリプト）"; do
  NOAI=1 run TAZUNA_PR_BODY="使ったAI: $v"
  [ $rc -eq 0 ] && ok || ng "通す「$v」: $out"
done
NOAI=1 run TAZUNA_PR_BODY=$'対象要件: なし' TAZUNA_PR_DRAFT=1
[ $rc -eq 0 ] && echo "$out" | grep -q 'WARN.*使ったAI' && ok || ng "ドラフトでは警告: $out"

# 設計書と実装を同じ PR で変えたら警告
git -C "$w" init -q -b main; mkdir -p "$w/docs/design" "$w/src"; echo a > "$w/README.md"
git -C "$w" add -A; git -C "$w" -c user.email=t@t -c user.name=t commit -qm base; git -C "$w" checkout -q -b change
echo x > "$w/docs/design/S-22-001_予約登録.md"; echo y > "$w/src/A.java"
git -C "$w" add -A; git -C "$w" -c user.email=t@t -c user.name=t commit -qm change
run TAZUNA_PR_BODY='対象要件: なし' DESIGN_BASE_REF=main
[ $rc -eq 0 ] && echo "$out" | grep -q '同じ PR で設計書（1 ファイル）と実装（1 ファイル）' && ok || ng "設計書と実装を同じ PR で変えたら警告: $out"
rm -rf "$w"

# コメントの「対応」「未対応」を本文に足す。後の行が勝つ。tazuna のレポートのコメントとコードの中は読まない
w=$(mktemp -d)
printf '未対応: S-13-001/D-10007/3（結合試験へ引き渡し）\n' > "$w/body.md"
cat > "$w/c.json" <<'J'
["途中の報告です\n未対応: S-13-001/D-10006/1（予約の機能の範囲）\n```\n未対応: S-99-001/D-00001/1（コードの中）\n```",
 {"body": "<!-- tazuna:pr-report -->\n未対応: S-98-001/D-00001/1（レポート）"},
 {"body": "直しました\n- 対応: S-13-001/D-10006/1（OperationLogTest）"}]
J
merged=$(python3 "$REP" body --body-file "$w/body.md" --comments-file "$w/c.json")
echo "$merged" | grep -q '^## コメントから' && ok || ng "コメントの行を本文に足す: $merged"
left=$(cd "$ROOT/scripts/report" && python3 -c "import sys, report; print(sorted(report.unhandled(sys.stdin.read())))" <<< "$merged")
[ "$left" = "['S-13-001/D-10007/3']" ] && ok || ng "後の「対応」で未対応を外し、レポートとコードの中は読まない: $left"
rm -rf "$w"

echo "pr-body: ${pass} 件成功 / ${fail} 件失敗"
[ "$fail" -eq 0 ]
