#!/usr/bin/env bash
# scripts/dev/setup.sh（作業環境を揃える）の自己テスト。何も入れない --check と、pom.xml の版の読み方を確かめる。
set -u
cd "$(dirname "$0")/../../.." || exit 2
ROOT="$PWD"; pass=0; fail=0
ok() { pass=$((pass + 1)); }
ng() { fail=$((fail + 1)); echo "NG: $1"; }
w=$(mktemp -d); trap 'rm -rf "$w"' EXIT
mkdir -p "$w/scripts/dev" && cp "$ROOT/scripts/dev/setup.sh" "$w/scripts/dev/"
bash -n "$ROOT/scripts/dev/setup.sh" && ok || ng "文法の誤りがない"
# 入っていない版（JDK 99）を求める pom では、--check が足りないものを出して 1 で終わる（何も入れない）
printf '<project><properties><maven.compiler.release>99</maven.compiler.release></properties></project>\n' > "$w/pom.xml"
out=$(HOME="$w" bash "$w/scripts/dev/setup.sh" --check 2>&1); rc=$?
[ $rc = 1 ] && grep -q "足りないもの: .*JDK 99" <<<"$out" && ok || ng "入っていない JDK を足りないものとして出す（$out）"
[ ! -f "$w/.mavenrc" ] && ok || ng "--check では何も書かない"
# 入っている版なら揃っている（この環境の java の版で試す）
v=$(java -version 2>&1 | sed -n 's/.*version "\([0-9][0-9]*\).*/\1/p' | head -1)
if [ -n "$v" ] && command -v mvn >/dev/null 2>&1 && python3 -c 'import openpyxl' 2>/dev/null; then
  printf '<project><properties><maven.compiler.release>%s</maven.compiler.release></properties></project>\n' "$v" > "$w/pom.xml"
  out=$(HOME="$w" bash "$w/scripts/dev/setup.sh" --quick 2>&1)
  grep -q "作業環境は揃っています（JDK $v" <<<"$out" && ok || ng "揃っていれば何もしない（$out）"
  grep -q "^JAVA_HOME=" "$w/.mavenrc" 2>/dev/null && ok || ng "mvn が使う JDK を ~/.mavenrc に書く"
fi
echo "dev-setup: ${pass} 件成功 / ${fail} 件失敗"
[ "$fail" -eq 0 ]
