#!/usr/bin/env bash
# scripts/lint/common/lock_order.py（COMMON-013）の自己テスト。
# ロックの共通順と、DDL の外部キーの連鎖（親を消すと子もロックされる）が逆順なら止め、順にない子は警告にする。
set -u
cd "$(dirname "$0")/../../.." || exit 2
ROOT="$PWD"; PY="$ROOT/scripts/lint/common/lock_order.py"; SNAP="$ROOT/scripts/lint/tests/snapshot-for-test.py"
pass=0; fail=0
ok() { pass=$((pass + 1)); }
ng() { fail=$((fail + 1)); echo "NG: $1"; }

w=$(mktemp -d); mkdir -p "$w/docs/design" "$w/db/schema"
python3 "$SNAP" "$w/docs/design/ID設計.md" "S-11-001|方式設計書|" "S-20-001|データモデル設計書|"
printf '# S-20-001 データモデル設計書：データモデル設計書\n\n## D-05020 テーブル一覧\n\n- [1] member 会員（トランザクション）\n- [2] app_session 共有DBセッション（トランザクション）\n- [3] token 受付トークン（トランザクション）\n- [4] hold 仮押さえ（トランザクション）\n' > "$w/docs/design/S-20-001_データモデル設計書.md"
order() { printf '# S-11-001 方式設計書：方式設計書\n\n## D-06007 ロックの順序\n\n- [1] 共通順は %s とする。\n' "$1" > "$w/docs/design/S-11-001_方式設計書.md"; }
printf 'CREATE TABLE app_session (\n    session_hash TEXT PRIMARY KEY,\n    member_id BIGINT,\n    CONSTRAINT fk_s FOREIGN KEY (member_id) REFERENCES member (member_id) ON DELETE SET NULL\n);\n' > "$w/db/schema/app_session.sql"
printf 'CREATE TABLE token (\n    id BIGINT PRIMARY KEY,\n    session_hash TEXT NOT NULL\n        REFERENCES app_session (session_hash) ON DELETE CASCADE\n);\n' > "$w/db/schema/token.sql"
printf 'CREATE TABLE member (\n    member_id BIGINT PRIMARY KEY\n);\n' > "$w/db/schema/member.sql"
run() { out=$(python3 "$PY" "$w" 2>&1); rc=$?; }

order "会員→セッション→受付トークン"
run; [ $rc -eq 0 ] && ! echo "$out" | grep -q ERROR && ok || ng "親→子の順なら通す: $out"
order "会員→受付トークン→セッション"
run; [ $rc -ne 0 ] && echo "$out" | grep -q 'ERROR \[COMMON-013\] db/schema/token.sql' && ok || ng "子（連鎖で消える側）が親より前なら止める: $out"
order "会員→仮押さえ→予約"
run; [ $rc -eq 0 ] && echo "$out" | grep -q 'WARN  \[COMMON-013\].*app_session は member から ON DELETE SET NULL' && ok || ng "順にある親から連鎖する子が順にないなら警告: $out"
echo "$out" | grep -q '「予約」がテーブル一覧' && ok || ng "論理名にない名前は警告: $out"
order "member→token→app_session"
run; [ $rc -ne 0 ] && ok || ng "物理名の並びも読む: $out"
rm -rf "$w"

echo "lock-order: ${pass} 件成功 / ${fail} 件失敗"
[ "$fail" -eq 0 ]
