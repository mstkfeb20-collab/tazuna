#!/usr/bin/env bash
# scripts/report/main_failure.py の自己テスト。main の失敗の種類（デグレ・テストが弱い・Lint）を見分けて issue の本文を作る。
set -u
cd "$(dirname "$0")/../../.." || exit 2
ROOT="$PWD"; PY="$ROOT/scripts/report/main_failure.py"
pass=0; fail=0
ok() { pass=$((pass + 1)); }
ng() { fail=$((fail + 1)); echo "NG: $1"; }
w=$(mktemp -d); mkdir -p "$w/s" "$w/q/target/pit-reports"
cat > "$w/q/target/pit-reports/mutations.xml" <<'X'
<mutations>
<mutation detected='true' status='KILLED'><mutatedClass>a.B</mutatedClass><mutator>x.MathMutator</mutator><lineNumber>3</lineNumber><description>d1</description></mutation>
<mutation detected='false' status='SURVIVED'><mutatedClass>a.Fee</mutatedClass><mutator>org.pitest.ConditionalsBoundaryMutator</mutator><lineNumber>42</lineNumber><description>changed conditional boundary</description></mutation>
</mutations>
X
out=$(python3 "$PY" --build failure --sha abcdef1234 --run-url U --surefire "$w/s" --quality "$w/q")
echo "$out" | head -1 | grep -q '【main の失敗】main abcdef1: ミューテーション（テストが弱い）' && ok || ng "テストが通っていて変異が生き残ったら、テストが弱い: $(echo "$out" | head -1)"
echo "$out" | grep -q '| a.Fee | 42 | ConditionalsBoundaryMutator |' && echo "$out" | grep -q '50%（1/2）' && ok || ng "生き残った変異とスコア: $out"
cat > "$w/s/TEST-a.BTest.xml" <<'X'
<testsuite><testcase classname="a.BTest" name="adds"><failure message="expected 2 but was 3">trace</failure></testcase><testcase classname="a.BTest" name="ok"/></testsuite>
X
out=$(python3 "$PY" --build failure --harness failure --sha abcdef1234 --surefire "$w/s" --quality "$w/q")
echo "$out" | head -1 | grep -q 'ハーネス（Lint・hooks）・単体テスト（デグレ）' && ok || ng "単体テストの失敗はデグレ（Lint も並べる）: $(echo "$out" | head -1)"
echo "$out" | grep -q '| a.BTest | adds | expected 2 but was 3 |' && echo "$out" | grep -q 'すぐ直す' && ok || ng "落ちたテストの一覧と急ぎ: $out"
rm -rf "$w"
echo "main-failure: ${pass} 件成功 / ${fail} 件失敗"
[ "$fail" -eq 0 ]
