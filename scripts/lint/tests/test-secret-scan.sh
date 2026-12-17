#!/usr/bin/env bash
# COMMON-018（秘密値）の自己テスト。見本の値はこのファイルの中で組み立て、本物に見える文字列をリポジトリに置かない
set -u
ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
CHECK="$ROOT/scripts/lint/common/secret-scan.sh"
pass=0; fail=0
ok() { pass=$((pass+1)); }; ng() { fail=$((fail+1)); echo "NG: $1"; }
run() { out=$(TAZUNA_ROOT="$w" bash "$CHECK" 2>&1); rc=$?; }
new() { rm -rf "$w"; w=$(mktemp -d); mkdir -p "$w/src/main/resources" "$w/harness"; }
w=$(mktemp -d)

new; printf 'spring:\n  datasource:\n    password: ${DB_PASSWORD}\napi-key: ${CARD_PAYMENT_API_KEY:}\nurl: https://api.payment.invalid/\n' > "$w/src/main/resources/application.yml"
run; [ $rc -eq 0 ] && ok || ng "参照・空・.invalid は通す: $out"

new; printf 'spring:\n  datasource:\n    password: %s\n' "S3cr$(echo et)Value9" > "$w/src/main/resources/application.yml"
run; [ $rc -ne 0 ] && grep -q 'application.yml:3' <<<"$out" && grep -q '設定の秘密値（password）' <<<"$out" && ! grep -q 'S3cr' <<<"$out" && ok || ng "設定ファイルのパスワードを止め、値は伏せて出す: $out"

new; printf 'key = "%s"\n' "AKIA$(printf 'ABCDEFGHIJKLMNOP')" > "$w/src/main/resources/Keys.java"
run; [ $rc -ne 0 ] && grep -q 'AWS のアクセスキー' <<<"$out" && ok || ng "形のはっきりしたキーはどのファイルでも止める: $out"

new; printf -- '-----BEGIN %s-----\nMIIE\n' "RSA PRIVATE KEY" > "$w/id_rsa"
run; [ $rc -ne 0 ] && grep -q '秘密鍵' <<<"$out" && ok || ng "秘密鍵を止める: $out"

new; printf 'String password = "%s";\n' "NotAConfigFile9" > "$w/src/main/resources/A.java"
run; [ $rc -eq 0 ] && ok || ng "設定の形の検査は設定ファイルだけ（コードの変数名で誤検知しない）: $out"

new; v="S3cr$(echo et)Value9"; printf 'password: %s\n' "$v" > "$w/src/main/resources/test.yml"; printf 'src/main/resources/test.yml\t%s\n' "$v" > "$w/harness/secret-allow.txt"
run; [ $rc -eq 0 ] && ok || ng "人が許可したパスと値は通す: $out"

new; printf 'url: jdbc:postgresql://app:%s@db.invalid/x\n' "Real$(echo Pass)9" > "$w/src/main/resources/a.properties"
run; [ $rc -ne 0 ] && grep -q 'URL の中のパスワード' <<<"$out" && ok || ng "URL の中のパスワードを止める: $out"

rm -rf "$w"
echo "secret-scan: ${pass} 件成功 / ${fail} 件失敗"
[ "$fail" -eq 0 ]
