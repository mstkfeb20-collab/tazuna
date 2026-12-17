#!/usr/bin/env bash
# COMMON-016（配る型のファイルの保護）と COMMON-017（テストを止める）の自己テスト
set -u
ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
P16="$ROOT/scripts/lint/common/protected-coverage.sh"
P17="$ROOT/scripts/lint/common/tests-not-skipped.sh"
pass=0; fail=0
ok() { pass=$((pass+1)); }; ng() { fail=$((fail+1)); echo "NG: $1"; }

w=$(mktemp -d); mkdir -p "$w/harness" "$w/.github/hooks"
printf '# c\nharness/a.md\n.github/agents/x.agent.md\nscripts/dev/setup.sh\n' > "$w/harness/tazuna-paths.txt"
printf '# c\nharness/a.md\n.github/agents/*\n' > "$w/.github/hooks/protected-paths.txt"
out=$(TAZUNA_ROOT="$w" bash "$P16" 2>&1); rc=$?
[ $rc -ne 0 ] && grep -q 'scripts/dev/setup.sh が、エージェントの編集から守られていません' <<<"$out" && ! grep -q 'agents' <<<"$out" && ok || ng "守られていない配るファイルを止め、* のパターンは守られていると見る: $out"
echo 'scripts/dev/*' >> "$w/.github/hooks/protected-paths.txt"
TAZUNA_ROOT="$w" bash "$P16" >/dev/null 2>&1 && ok || ng "全部守られていれば通す"
rm -rf "$w"

w=$(mktemp -d); mkdir -p "$w/src/test/java/x"
printf 'class A {\n  @Test\n  void a() {}\n}\n' > "$w/src/test/java/x/A.java"
TAZUNA_ROOT="$w" bash "$P17" >/dev/null 2>&1 && ok || ng "止めていなければ通す"
printf 'class B {\n  @Disabled("あとで")\n  @Test\n  void b() {}\n}\n' > "$w/src/test/java/x/B.java"
out=$(TAZUNA_ROOT="$w" bash "$P17" 2>&1); rc=$?
[ $rc -ne 0 ] && grep -q 'B.java:2' <<<"$out" && ok || ng "@Disabled を止める: $out"
rm "$w/src/test/java/x/B.java"
printf 'class C {\n  // @Disabled と書いた説明\n}\n' > "$w/src/test/java/x/C.java"
TAZUNA_ROOT="$w" bash "$P17" >/dev/null 2>&1 && ok || ng "コメントの中の文字は見ない"
printf '<project><properties><skipTests>true</skipTests></properties><skip>${tazuna.mutation.skip}</skip></project>\n' > "$w/pom.xml"
out=$(TAZUNA_ROOT="$w" bash "$P17" 2>&1); rc=$?
[ $rc -ne 0 ] && grep -q 'pom.xml:1' <<<"$out" && ok || ng "pom の skipTests=true を止める: $out"
printf '<project><skip>${tazuna.mutation.skip}</skip><testFailureIgnore>false</testFailureIgnore></project>\n' > "$w/pom.xml"
TAZUNA_ROOT="$w" bash "$P17" >/dev/null 2>&1 && ok || ng "ミューテーションの skip と false は通す"
rm -rf "$w"
echo "protect-and-skip: ${pass} 件成功 / ${fail} 件失敗"
[ "$fail" -eq 0 ]
