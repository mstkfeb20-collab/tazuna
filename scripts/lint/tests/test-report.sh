#!/usr/bin/env bash
# scripts/report/report.py の自己テスト。一時的な git リポジトリで PR 単位と日次のレポートを作り、数え方を確かめる。
set -u
cd "$(dirname "$0")/../../.." || exit 2
ROOT="$PWD"; PY="$ROOT/scripts/report/report.py"; pass=0; fail=0
w=$(mktemp -d); trap 'rm -rf "$w"' EXIT
check() { if grep -qF -- "$2" <<<"$3"; then pass=$((pass + 1)); else fail=$((fail + 1)); echo "NG: $1（「$2」がない）"; echo "$3" | sed 's/^/    /'; fi; }
g() { git -C "$w" -c user.email=t@t -c user.name=t "$@"; }

mkdir -p "$w/docs/requirements" "$w/docs/tasks" "$w/src/test" "$w/.github/hooks"
g init -q; g checkout -q -b develop
printf 'docs/requirements/*\n' > "$w/.github/hooks/protected-paths.txt"
cat > "$w/docs/requirements/a.md" <<'MD'
## REQ-22001 予約取消

- 完了条件:
  - 取り消せる

## テスト仕様：予約取消（S-26-001）

- 前日は取り消せる（S-26-001/D-15001/1・テスト観点・ケース）
- 当日は取り消せない（S-26-001/D-15001/2・テスト観点・ケース）
- 実機で確かめる（S-26-001/D-15008/1・実機確認）

### 実装するときの条件（S-26-001）

- 本物のデータは使わない（S-26-001/D-15002/1・テストデータ）
MD
g add -A; g commit -qm base
echo '@Tag("REQ-22001") @Tag("S-26-001/D-15001/1")' > "$w/src/test/ATest.java"
echo x >> "$w/docs/requirements/a.md"
g add -A; g commit -qm feature
body=$'対象要件: REQ-22001\n\n未対応: S-26-001/D-15008/1（銀行のテスト環境が用意できない）\n> 未対応: S-26-001/D-15001/2（引用は数えない）'
out=$(TAZUNA_ROOT="$w" python3 "$PY" pr --base HEAD~1 --body-file <(printf '%s' "$body") --lint ok)
check "テスト仕様の行を数える（### の下は数えない）" "テストで確かめた 1 ・ 未対応と書いた 1 ・ **どちらでもない 1** （全 3 行）" "$out"
check "どちらでもない行を出す" "- [ ] S-26-001/D-15001/2 当日は取り消せない" "$out"
check "未対応の理由を出す" "- 未対応 S-26-001/D-15008/1: 銀行のテスト環境が用意できない" "$out"
check "保護ファイルの変更を出す" "保護ファイルの変更: **docs/requirements/a.md**" "$out"
# 設計書から直接読んだ行: 転記先にある・ない・設計書にない、に分ける
mkdir -p "$w/docs/design"
python3 "$ROOT/scripts/lint/tests/snapshot-for-test.py" "$w/docs/design/ID設計.md" "S-22-001|予約取消|"
printf '# S-22-001 予約取消\n\n## D-01002 処理の目的・利用者\n\n- [1] 会員が自分の予約を取り消す\n- [2] 窓口担当が電話で受けた予約を取り消す\n' > "$w/docs/design/S-22-001_予約取消.md"
printf -- '- 会員が取り消す（S-22-001/D-01002/1・目的）\n' > "$w/docs/tasks/S-22-001_予約取消.md"
body=$'対象要件: REQ-22001\n設計書から: S-22-001/D-01002/2（窓口からの取消が要件にない）\n設計書から: S-22-001/D-01002/1（念のため）\n設計書から: S-22-001/D-01002/9（書き間違い）'
out=$(TAZUNA_ROOT="$w" python3 "$PY" pr --base HEAD~1 --body-file <(printf '%s' "$body"))
check "設計書から読んだ行を数える" "実装・テストの根拠にした設計書の行 3 件" "$out"
check "転記先にない行は、直す候補" "**転記先にない**（転記の漏れか、設計書の置き場所の誤り。転記ツールか設計書を直す候補）

- S-22-001/D-01002/2: 窓口からの取消が要件にない" "$out"
check "転記先にある行" "転記先にある（設計書を見なくてよかった）

- S-22-001/D-01002/1: 念のため" "$out"
check "設計書にない行ID" "- S-22-001/D-01002/9: 書き間違い" "$out"
rm -r "$w/docs/design" "$w/docs/tasks/S-22-001_予約取消.md"
out=$(TAZUNA_ROOT="$w" python3 "$PY" pr --base HEAD~1 --body-file <(printf '対象要件: なし') )
check "対象要件なし" "対象要件: なし" "$out"
out=$(TAZUNA_ROOT="$w" python3 "$PY" daily --branch develop --since "2000-01-01")
check "日次: 新しい要件" "新しく決まった要件: REQ-22001" "$out"
check "日次: テストありになった要件" "テストありになった要件: REQ-22001" "$out"
out=$(TAZUNA_ROOT="$w" python3 "$PY" daily --branch nothing)
check "日次: ないブランチ" "ブランチ nothing がありません" "$out"
[ -z "$(git -C "$w" worktree list | sed 1d)" ] && pass=$((pass + 1)) || { fail=$((fail + 1)); echo "NG: 前日のツリーを片付ける"; }

# 単体のゲートの結果（JaCoCo・PIT・SpotBugs）
q="$w/quality"; mkdir -p "$q/jacoco" "$q/pit"
printf '<report name="x"><counter type="BRANCH" missed="2" covered="18"/></report>' > "$q/jacoco/jacoco.xml"
printf '<mutations><mutation detected="true"/><mutation detected="true"/><mutation detected="false"/><mutation detected="true"/></mutations>' > "$q/pit/mutations.xml"
printf '<BugCollection><BugInstance type="SQL_INJECTION_JDBC"><Class classname="a.Repo"/></BugInstance></BugCollection>' > "$q/spotbugsXml.xml"
out=$(TAZUNA_ROOT="$w" python3 "$PY" pr --base HEAD --body-file <(printf '対象要件: なし') --quality "$q")
check "分岐カバレッジを出す" "- 分岐カバレッジ: 90%（18/20）" "$out"
check "ミューテーションスコアを出す" "- ミューテーション: 75%（3/4）" "$out"
check "セキュリティの指摘を出す" "  - SQL_INJECTION_JDBC（a.Repo）" "$out"
# 設計由来のテストの書き換え
printf 'class BTest {\n    @Test\n    @Tag("S-26-001/D-15003/1")\n    void fee() {\n        assertEquals(300, fee());\n    }\n\n    @Test\n    void other() {\n        assertEquals(1, one());\n    }\n}\n' > "$w/src/test/BTest.java"
g add -A; g commit -qm btest
sed -i 's/assertEquals(300/assertEquals(299/' "$w/src/test/BTest.java"; g commit -qam rewrite
out=$(TAZUNA_ROOT="$w" python3 "$PY" pr --base HEAD~1 --body-file <(printf '対象要件: なし'))
check "設計の行が変わらないのに、設計由来のテストを書き換えたら出す" "- src/test/BTest.java: S-26-001/D-15003/1" "$out"
sed -i 's/assertEquals(1, one/assertEquals(2, one/' "$w/src/test/BTest.java"; g commit -qam other
out=$(TAZUNA_ROOT="$w" python3 "$PY" pr --base HEAD~1 --body-file <(printf '対象要件: なし'))
grep -q '設計由来のテストの書き換え' <<<"$out" && { fail=$((fail + 1)); echo "NG: 行IDのないテストの書き換えは出さない"; } || pass=$((pass + 1))
sed -i 's/assertEquals(299/assertEquals(310/' "$w/src/test/BTest.java"; echo y >> "$w/docs/requirements/a.md"; g commit -qam redesign
out=$(TAZUNA_ROOT="$w" python3 "$PY" pr --base HEAD~1 --body-file <(printf '対象要件: なし'))
grep -q '設計由来のテストの書き換え' <<<"$out" && { fail=$((fail + 1)); echo "NG: 要件も変えた PR は出さない"; } || pass=$((pass + 1))

# ドラフトの PR を、レビュー準備完了のときの厳しさで確かめた結果を出す
printf '未対応 X の理由「Y」から、行き先が読めません\n' > "$w/ready.txt"
out=$(TAZUNA_ROOT="$w" python3 "$PY" pr --base HEAD~1 --body-file <(printf '対象要件: なし') --ready-check "$w/ready.txt")
grep -q 'レビュー準備完了にすると止まるもの' <<<"$out" && grep -q '^- 未対応 X の理由' <<<"$out" && pass=$((pass + 1)) || { fail=$((fail + 1)); echo "NG: 止まるものを出す: $out"; }
: > "$w/ready.txt"
out=$(TAZUNA_ROOT="$w" python3 "$PY" pr --base HEAD~1 --body-file <(printf '対象要件: なし') --ready-check "$w/ready.txt")
grep -q 'レビュー準備完了にすると止まるもの' <<<"$out" && { fail=$((fail + 1)); echo "NG: 止まるものがなければ出さない"; } || pass=$((pass + 1))

# テストのまだない要件を分ける（tazuna #75）: issue もテストもない・issue はある・付け忘れの見込み
x=$(mktemp -d); mkdir -p "$x/docs/requirements" "$x/src/test" "$x/src/main"
printf '# 要件\n\n## REQ-21013 SC-11予約取消（画面設計書）\n\n## REQ-23006 J160保持期間切れの削除（ジョブ設計書）\n\n## REQ-22001 予約登録\n\n## REQ-23008 J180支払期限の案内（ジョブ設計書）\n' > "$x/docs/requirements/S-22-001_a.md"
printf '@Tag("REQ-22001")\n@Tag("S-23-006/D-15001/1")\n' > "$x/src/test/ATest.java"
out=$(cd "$ROOT/scripts/report" && TAZUNA_ROOT="$x" python3 -c "
import report
reqs, _ = report.requirements(report.ROOT); refs = report.test_refs(report.ROOT)
print(report.untested_split(report.ROOT, reqs, refs))
print(report.issues_for(['REQ-21013', 'REQ-23008'], report.req_labels(report.ROOT), [(201, 'J180 の案内を作る', ''), (240, '別', '範囲外: SC-11')]))
print('\n'.join(report.untested_lines(report.ROOT, reqs, refs, [(201, 'J180 の案内を作る', '')])))
print('\n'.join(report.untested_lines(report.ROOT, reqs, refs, None)))" 2>&1)
check "付け忘れの見込みと手がかりなしに分ける" "(['REQ-23006'], ['REQ-21013', 'REQ-23008'])" "$out"
check "題の ID で結び、本文の言及では結ばない" "{'REQ-23008': [201]}" "$out"
check "issue もテストもない要件を先に出す" "**issue もテストもない（作るものが見えていない）: 1 件**" "$out"
check "その要件の名前を出す" "    - REQ-21013 SC-11予約取消（画面設計書）" "$out"
check "issue のある要件は番号を添える" "issue はある: REQ-23008（#201）" "$out"
check "付け忘れの見込みを出す" "付け忘れの見込み（要件の設計書の行をテストかコードが指している。要件の @Tag を足す）: REQ-23006" "$out"
check "issue を読めなければそう出す" "開いている issue を読めませんでした" "$out"
rm -rf "$x"

echo "report: ${pass} 件成功 / ${fail} 件失敗"
[ "$fail" -eq 0 ]
