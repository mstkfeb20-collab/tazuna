#!/usr/bin/env bash
# COMMON-019（業務の値と状態の直書き）の自己テスト
set -u
ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
CHECK="$ROOT/scripts/lint/common/hardcode.sh"
pass=0; fail=0
ok() { pass=$((pass+1)); }; ng() { fail=$((fail+1)); echo "NG: $1"; }
run() { out=$(TAZUNA_ROOT="$w" bash "$CHECK" 2>&1); rc=$?; }
w=$(mktemp -d)
new() {
  rm -rf "$w"; w=$(mktemp -d)
  mkdir -p "$w/docs/design" "$w/src/main/resources/templates" "$w/src/main/java/x/domain" "$w/src/main/java/x/infrastructure" "$w/db/schema" "$w/harness"
  printf '# S-17-001 共通部品設計書\n\n## D-04010 変わりうるパラメータの持ち方\n\n- [1] 振込の期限: 21日前（設定: app.reservation.bank-transfer-days）\n- [2] 1予約の人数の上限: 9人（設定: app.reservation.max-party）\n' > "$w/docs/design/S-17-001_共通部品設計書.md"
  printf 'app:\n  reservation:\n    bank-transfer-days: 21\n    max-party: 9\n' > "$w/src/main/resources/application.yml"
  printf "CREATE TABLE r (status VARCHAR(10) NOT NULL CHECK (status IN ('RESERVED', 'CANCELLED')));\n" > "$w/db/schema/r.sql"
}

new; run; [ $rc -eq 0 ] && ok || ng "直書きがなければ通す: $out"

new; printf 'E-00011=振込は出発日の21日前までしか選べません\n' > "$w/src/main/resources/messages.properties"
run; [ $rc -ne 0 ] && grep -q 'messages.properties:1' <<<"$out" && grep -q '振込の期限' <<<"$out" && ok || ng "メッセージの「21日前」を止める: $out"

new; printf '<input type="number" min="0" max="9">\n' > "$w/src/main/resources/templates/a.html"
run; [ $rc -ne 0 ] && grep -q '画面の雛形の属性' <<<"$out" && ok || ng "人数の上限の max=\"9\" を止める: $out"

new; printf 'class S { String q = "select * from r where status = '"'"'RESERVED'"'"'"; }\n' > "$w/src/main/java/x/infrastructure/S.java"
run; [ $rc -ne 0 ] && grep -q '状態の値 RESERVED' <<<"$out" && ok || ng "domain の外の SQL の状態の直書きを止める: $out"

new; printf 'enum Status { RESERVED, CANCELLED; String code() { return "RESERVED"; } }\n' > "$w/src/main/java/x/domain/Status.java"
run; [ $rc -eq 0 ] && ok || ng "domain の状態の定義は通す: $out"

new; printf 'app:\n  reservation:\n    max-party: 9\n' > "$w/src/main/resources/application.yml"
run; [ $rc -ne 0 ] && grep -q 'bank-transfer-days が設定ファイル' <<<"$out" && ok || ng "設定のキーがなければ止める: $out"

new; printf 'E-00011=振込は出発日の21日前まで\n' > "$w/src/main/resources/messages.properties"; printf 'src/main/resources/messages.properties\t21日前\t#150\n' > "$w/harness/hardcode-allow.txt"
run; [ $rc -eq 0 ] && grep -q '#150 として許している' <<<"$out" && ok || ng "許可の一覧（issue つき）なら警告にとどめる: $out"

new; printf 'E-00011=振込は出発日の21日前まで\n' > "$w/src/main/resources/messages.properties"; printf 'src/main/resources/messages.properties\t21日前\tあとで\n' > "$w/harness/hardcode-allow.txt"
run; [ $rc -ne 0 ] && ok || ng "issue の番号がない許可は効かない: $out"

new; printf 'E-00011=振込は出発日の21日前まで # tazuna:allow-literal 見本\n' > "$w/src/main/resources/messages.properties"
run; [ $rc -ne 0 ] && ok || ng "コードの行に印を書いても通さない（通せるのは人が書く一覧だけ）: $out"

new; printf 'E-00011=振込は出発日の21日前まで\n' > "$w/src/main/resources/messages.properties"; printf 'src/main/resources/messages.properties\t21日前\t\t受け入れる: 外の形式の見本（山田・2026-12-20）\n' > "$w/harness/hardcode-allow.txt"
run; [ $rc -eq 0 ] && grep -q '受け入れ（外の形式の見本' <<<"$out" && ok || ng "一覧に「受け入れる: 理由」があれば警告にとどめる: $out"

new; printf '\n- [3] 取消料率は上流01に定める値を一元管理する。\n' >> "$w/docs/design/S-17-001_共通部品設計書.md"
run; [ $rc -eq 0 ] && grep -q 'S-17-001/D-04010/3 : 業務の値の行が' <<<"$out" && ok || ng "形になっていない D-04010 の行は警告: $out"

new; printf 'class P { int limit(int n) { return n > 7 ? 7 : n; } }\n' > "$w/src/main/java/x/domain/P.java"
run; [ $rc -eq 0 ] && grep -q '数字の直書き（マジックナンバー）が 1 行' <<<"$out" && ok || ng "domain の数字の直書きは警告: $out"

new; printf 'E-00011=振込は出発日の21日前まで\n' > "$w/src/main/resources/messages.properties"
b=$(python3 "$ROOT/scripts/lint/common/hardcode.py" "$w" --baseline "#150" 2>/dev/null)
grep -q $'messages.properties\t21日前\t#150' <<<"$b" && ok || ng "--baseline で許可の一覧の行を出す: $b"

new; printf 'E-00011=振込は出発日の{0}日前まで\n' > "$w/src/main/resources/messages.properties"; printf 'src/main/resources/messages.properties\t21日前\t#150\n' > "$w/harness/hardcode-allow.txt"
run; [ $rc -ne 0 ] && grep -q 'hardcode-allow.txt:1' <<<"$out" && grep -q 'この行を消す' <<<"$out" && ok || ng "直してもう見つからない許可の行は消させる: $out"

rm -rf "$w"
echo "hardcode: ${pass} 件成功 / ${fail} 件失敗"
[ "$fail" -eq 0 ]
