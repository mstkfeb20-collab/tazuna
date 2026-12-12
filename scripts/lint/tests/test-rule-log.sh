#!/usr/bin/env bash
# scripts/lint/common/rule-log-format.sh（COMMON-005）の自己テスト。防ぐ層と直す場所の値、古い表（直す場所の列なし）を確かめる。
set -u
cd "$(dirname "$0")/../../.." || exit 2
ROOT="$PWD"; SH="$ROOT/scripts/lint/common/rule-log-format.sh"
pass=0; fail=0
ok() { pass=$((pass + 1)); }
ng() { fail=$((fail + 1)); echo "NG: $1"; }
w=$(mktemp -d); mkdir -p "$w/harness"
log() { printf '%s\n' "# 記録" "" "$@" > "$w/harness/rule-log.md"; out=$(TAZUNA_ROOT="$w" bash "$SH" 2>&1); rc=$?; }

log '| 日付 | 内容 | 原因 | 防ぐ層 | 直す場所 | 対応 | 記録者 |' '| --- | --- | --- | --- | --- | --- | --- |' '| 2026-12-01 | a | b | Lint | 型 | | x |'
[ $rc -eq 0 ] && ok || ng "正しい値は通す: $out"
log '| 日付 | 内容 | 原因 | 防ぐ層 | 直す場所 | 対応 | 記録者 |' '| --- | --- | --- | --- | --- | --- | --- |' '| 2026-12-01 | a | b | Lint | tazuna | | x |'
[ $rc -ne 0 ] && echo "$out" | grep -q "直す場所 'tazuna'" && ok || ng "直す場所の値を確かめる: $out"
log '| 日付 | 内容 | 原因 | 防ぐ層 | 直す場所 | 対応 | 記録者 |' '| --- | --- | --- | --- | --- | --- | --- |' '| 2026-12-01 | a | b | レビュー | 案件 | | x |'
[ $rc -ne 0 ] && echo "$out" | grep -q "防ぐ層 'レビュー'" && ok || ng "防ぐ層の値を確かめる: $out"
log '| 日付 | 内容 | 原因 | 防ぐ層 | 対応 | 記録者 |' '| --- | --- | --- | --- | --- | --- |' '| 2026-12-01 | a | b | 文章 | x | y |'
[ $rc -eq 0 ] && ok || ng "直す場所の列がない古い表は通す: $out"
rm -rf "$w"
echo "rule-log: ${pass} 件成功 / ${fail} 件失敗"
[ "$fail" -eq 0 ]
