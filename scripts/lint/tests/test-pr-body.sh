#!/usr/bin/env bash
# scripts/lint/common/pr_body.py（COMMON-014）と、コメントの対応・未対応を本文に足す report.py body の自己テスト。
set -u
cd "$(dirname "$0")/../../.." || exit 2
ROOT="$PWD"; PY="$ROOT/scripts/lint/common/pr_body.py"; REP="$ROOT/scripts/report/report.py"
pass=0; fail=0
ok() { pass=$((pass + 1)); }
ng() { fail=$((fail + 1)); echo "NG: $1"; }
run() { out=$(env TAZUNA_IS_PR=1 "$@" python3 "$PY" "$w" 2>&1); rc=$?; }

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
