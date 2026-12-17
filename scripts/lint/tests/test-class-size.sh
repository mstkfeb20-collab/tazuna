#!/usr/bin/env bash
# COMMON-015（クラスの大きさ）の自己テスト
set -u
ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
CHECK="$ROOT/scripts/lint/common/class-size.sh"
pass=0; fail=0
w=$(mktemp -d); mkdir -p "$w/src/main/java/x"
for i in $(seq 1 401); do echo "// $i"; done > "$w/src/main/java/x/Big.java"
for i in $(seq 1 400); do echo "// $i"; done > "$w/src/main/java/x/Ok.java"
out=$(TAZUNA_ROOT="$w" bash "$CHECK" 2>&1); rc=$?
[ $rc -eq 0 ] && grep -q 'COMMON-015.*Big.java : 401 行' <<<"$out" && ! grep -q 'Ok.java' <<<"$out" && pass=$((pass+1)) || { fail=$((fail+1)); echo "NG: 401 行で警告し、400 行では警告しない（止めない）: $out"; }
out=$(TAZUNA_ROOT="$w" TAZUNA_CLASS_MAX_LINES=500 bash "$CHECK" 2>&1)
! grep -q 'COMMON-015' <<<"$out" && pass=$((pass+1)) || { fail=$((fail+1)); echo "NG: 上限を環境変数で変えられる"; }
rm -rf "$w"; w=$(mktemp -d)
out=$(TAZUNA_ROOT="$w" bash "$CHECK" 2>&1); rc=$?
[ $rc -eq 0 ] && [ -z "$out" ] && pass=$((pass+1)) || { fail=$((fail+1)); echo "NG: src/main/java がなければ何もしない"; }
rm -rf "$w"
echo "class-size: ${pass} 件成功 / ${fail} 件失敗"
[ "$fail" -eq 0 ]
