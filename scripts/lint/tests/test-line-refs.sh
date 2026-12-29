#!/usr/bin/env bash
# scripts/design/refs.py（行どうしの参照の逆引き）と line_refs.py（COMMON-022）の自己テスト。一時的な git リポジトリに設計書を置いて確かめる。
set -u
ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
PY="$ROOT/scripts/lint/common/line_refs.py"
REFS="$ROOT/scripts/design/refs.py"
pass=0; fail=0
w=$(mktemp -d); mkdir -p "$w/docs/design/mock" "$w/docs/proposals"
g() { git -C "$w" -c user.email=t@t -c user.name=t "$@"; }
put() { printf '%s\n' "$2" > "$w/docs/design/$1"; }
run() { python3 "$PY" "$w" "$@" 2>&1; }
refs() { TAZUNA_ROOT="$w" python3 "$REFS" "$@" 2>&1; }
# expect <名前> <ok|ng> <出力に含む文字（空なら見ない）> [--base ref]
expect() {
  local name="$1" want="$2" needle="$3"; shift 3
  local out rc got=ok; out=$(run "$@"); rc=$?; [ "$rc" -ne 0 ] && got=ng
  if [ "$got" = "$want" ] && { [ -z "$needle" ] || grep -qF -- "$needle" <<<"$out"; }; then pass=$((pass+1)); else fail=$((fail+1)); echo "NG: $name（期待 $want・結果 $got）"; echo "$out" | head -8; fi
}
# has <名前> <出力> <含む文字>・hasnt <名前> <出力> <含まない文字>
has() { if grep -qF -- "$3" <<<"$2"; then pass=$((pass+1)); else fail=$((fail+1)); echo "NG: $1（「$3」がない）"; echo "$2" | head -12; fi; }
hasnt() { if grep -qF -- "$3" <<<"$2"; then fail=$((fail+1)); echo "NG: $1（「$3」がある）"; echo "$2" | head -12; else pass=$((pass+1)); fi; }

# 元の決まり（処理設計書）。D-04003 は2つの書類にある
put S-22-012_送り直し.md '# S-22-012 処理設計書：送り直し

## D-04003 業務のルール
- [1] 送り直しは4回まで
- [2] （廃止。[3]で置き換え）古い決まり
- [3] 新しい決まり
- [4] 間隔は30分（[1] と同じ回数で数える）

## D-04004 状態と状態遷移
- [1] 送る
- [2] （廃止）→ S-13-001/D-10001/2 に移した
- [3] 止める
- [4] 照会する
- [5] 完了にする
- [6] 送らない
- [7] 成功した時にメールの送信要求を記録する（Masato 2026-12-28 決定 DR-0001）'
put S-22-015_片付け.md '# S-22-015 処理設計書：片付け

## D-04003 業務のルール
- [1] 片付けは毎時
- [2] [1] の片付けで全額取消が成功したら、メールを送る（S-22-012/D-04004/7）
- [3] 同じ書類の D-04003/1 と、続けて S-22-012/D-04004/3・/4、範囲 S-22-012/D-04004/5〜/6
- [4] 別の書類の続け S-22-012/D-04003/1・D-04004/1 と、本文のある書類の S-22-012/D-04003/3、D-04003/1
- [5] （廃止）S-22-012/D-04003/2 に従う
- [6] S-22-012/D-04003/2 に従う
- [7] 見出しごと S-22-012/D-04004 に従う
- [8] 種類だけ S-13/D-10001/1 と、書類の範囲 S-22-012〜015/D-04003/1'
put S-13-001_メッセージ.md '# S-13-001 メッセージ・ログ設計書

## D-10001 メッセージの一覧
- [1] M-00014 全額取消のお知らせ（S-22-012/D-04004/7、S-22-015/D-04003/2）
- [2] 移した行（S-22-012/D-04004/2 から移した）
- [3] 範囲 S-22-012/D-04004/1〜/3 のどれか'
put S-26-015_片付け.md '# S-26-015 テスト仕様書：片付け

## D-15001 テスト観点・ケース
- [1] 全額取消が成功するとメールの送信要求が1件記録される（S-22-012/D-04004/7）
- [2] [1] で、結果が不明の間は記録されない
- [3] 確かめる行を書いていない古い行

## D-15002 テストデータの準備
- [1] 会員を1人'
printf '<!-- 画面の根拠（S-22-012/D-04004/1・D-04003/3）。文言は D-10001/1 -->\n<p>x</p>\n' > "$w/docs/design/mock/SC-06.html"
printf '# 提案\n\n| D18 | 全額取消のメール（S-22-012/D-04004/7） |\n' > "$w/docs/proposals/p.md"
printf '# 決定の記録\n\n| 番号 | 日付 | 決めた人 | 決めたこと | 根拠（PR・issue・会話） |\n| --- | --- | --- | --- | --- |\n| DR-0001 | 2026-12-28 | Masato | 成功した時に送る | 会話 2026-12-28 |\n' > "$w/docs/design/decisions.md"

# ---- refs.py の読み方
out=$(refs to S-22-012/D-04004/7)
has "別の書類の行からの参照を引く" "$out" "S-22-015/D-04003/2"
has "メッセージの行からも引く" "$out" "S-13-001/D-10001/1"
has "テスト仕様の行からも引く" "$out" "S-26-015/D-15001/1"
has "提案からも引く" "$out" "docs/proposals/p.md:3"
has "見出しごとの参照も出す" "$out" "S-22-015/D-04003/7（見出しごと）"
hasnt "[n] は同じ見出しの行（別の書類の [n] ではない）" "$out" "S-26-015/D-15001/2"
out=$(refs to S-22-012/D-04004/4)
has "続け「・/4」を読む" "$out" "S-22-015/D-04003/3"
out=$(refs to S-22-012/D-04004/6)
has "範囲「/5〜/6」を読む" "$out" "S-22-015/D-04003/3"
out=$(refs to S-22-015/D-04003/1)
has "同じ書類の D-04003/1 は本文のある書類" "$out" "S-22-015/D-04003/3"
has "同じ見出しの [1] を読む" "$out" "S-22-015/D-04003/2"
has "「、D-04003/1」は本文のある書類" "$out" "S-22-015/D-04003/4"
out=$(refs to S-22-012/D-04004/1)
has "「・D-04004/1」は前の参照と同じ書類" "$out" "S-22-015/D-04003/4"
has "モックのコメントを読む" "$out" "docs/design/mock/SC-06.html:1"
out=$(refs to S-22-012/D-04003/1)
has "同じ書類の [1]（D-04003 の別の書類と取り違えない）" "$out" "S-22-012/D-04003/4"
hasnt "片付けの D-04003/1 は送り直しの D-04003/1 ではない" "$out" "S-22-015/D-04003/3 "
out=$(refs from S-22-015/D-04003/4)
has "from は指している先を出す" "$out" "S-22-012/D-04003/3"
out=$(refs from S-22-015/D-04003/8)
has "書類の種類だけの参照は、その種類の書類が1つならその書類" "$out" "S-13-001/D-10001/1"
has "書類の範囲を読む（はじめ）" "$out" "S-22-012/D-04003/1"
has "書類の範囲を読む（終わり）" "$out" "S-22-015/D-04003/1"
out=$(refs from docs/design/mock/SC-06.html:1)
has "モックの書類のない参照は、前の参照の書類" "$out" "S-22-012/D-04003/3"
out=$(refs to S-22-012/D-04003/2)
hasnt "廃止した行は指す側に数えない" "$out" "S-22-015/D-04003/5"
has "生きている行は、廃止した行を指していても出す" "$out" "S-22-015/D-04003/6"
out=$(refs to DR-0001)
has "DR 番号を指す行を引く" "$out" "S-22-012/D-04004/7"
refs export --out "$w/refs.json" >/dev/null
python3 - "$w/refs.json" <<'EOF' && pass=$((pass+1)) || { fail=$((fail+1)); echo "NG: export の形"; }
import json, sys
d = json.load(open(sys.argv[1]))
assert d["schema"] == "tazuna-refs/1"
e = [x for x in d["edges"] if x["from"] == "S-22-015/D-04003/6"][0]
assert e["to"] == "S-22-012/D-04003/2" and e["state"] == "abolished" and e["kind"] == "line"
n = {x["id"]: x for x in d["nodes"]}
assert n["S-22-012/D-04003/2"]["successors"] == ["S-22-012/D-04003/3"]
assert n["S-22-012/D-04004/2"]["successors"] == ["S-13-001/D-10001/2"]
EOF

# ---- Lint（base なし）
out=$(run); rc=$?
[ "$rc" -eq 0 ] && pass=$((pass+1)) || { fail=$((fail+1)); echo "NG: base がないときは止めない: $out"; }
has "廃止した行を指す行は警告" "$out" "S-22-015/D-04003/6） : 指している S-22-012/D-04003/2 は廃止した行です（置き換え先: S-22-012/D-04003/3）"
hasnt "「から移した」は前の行に触れているだけ" "$out" "S-13-001/D-10001/2）"
hasnt "範囲の中ほどの廃止した行は見ない" "$out" "S-13-001/D-10001/3）"
hasnt "廃止した行の中の参照は見ない" "$out" "S-22-015/D-04003/5）"
has "設計書の行を指さないテスト仕様の行の数" "$out" "テスト仕様の行が 1 行"

# ---- base と比べる
g init -q && g add -A && g commit -qm base
put S-22-015_片付け.md "$(cat "$w/docs/design/S-22-015_片付け.md" | sed 's/^- \[6\] S-22-012/- [6] 足した言葉 S-22-012/')"
expect "変えた行が廃止した行を指すと止める" ng "S-22-015/D-04003/6 が指している S-22-012/D-04003/2 は廃止した行です" --base HEAD
g checkout -q -- .
printf '%s\n' '- [8] 新しい行 D-04009/1 に従う' >> "$w/docs/design/S-22-015_片付け.md"
expect "足した行がない行を指すと止める" ng "S-22-015/D-04009/1 という行がありません" --base HEAD
g checkout -q -- .
sed -i 's/^- \[3\] 確かめる行を書いていない古い行/&\n- [4] 新しいテストの行/' "$w/docs/design/S-26-015_片付け.md"
expect "足したテスト仕様の行が設計書の行を指さないと止める" ng "テスト仕様の行 S-26-015/D-15001/4 が、確かめる設計書の行を指していません" --base HEAD
g checkout -q -- .
python3 - "$w/docs/design/S-26-015_片付け.md" <<'EOF'
import sys
p = sys.argv[1]; s = open(p, encoding="utf-8").read()
s = s.replace("- [3] 確かめる行を書いていない古い行\n", "- [3] 確かめる行を書いていない古い行\n- [4] [1] の続きで、2回目は記録されない\n")
s = s.replace("- [1] 会員を1人", "- [1] 会員を2人")
open(p, "w", encoding="utf-8").write(s)
EOF
expect "設計書の行を指すテスト仕様の行を [n] で指せば通る・データの準備は見ない" ok "" --base HEAD
g checkout -q -- .
sed -i 's/^- \[7\] 成功した時にメールの送信要求を記録する/- [7] 完了にした時にメールの送信要求を記録する/' "$w/docs/design/S-22-012_送り直し.md"
expect "変えた行を指す行が変わっていなければ一覧（警告）" ok "S-22-012/D-04004/7 を変えたのに、それを指している 3 件がこの PR で変わっていません" --base HEAD
out=$(refs changed --base HEAD)
has "changed は指している行と変えたかを出す" "$out" "S-26-015/D-15001/1"
has "changed は変えていない行を数える" "$out" "変えていない、指している行: 3 件"
hasnt "changed は提案を出さない" "$out" "docs/proposals/p.md"
sed -i 's/^- \[1\] 全額取消が成功すると/- [1] 全額取消を完了にすると/' "$w/docs/design/S-26-015_片付け.md"
out=$(refs changed --base HEAD)
has "同じ PR で変えた行は、変えたと出す" "$out" "この PR で変えた"
g checkout -q -- .
sed -i 's/（Masato 2026-12-28 決定 DR-0001）/（記録することは Masato 2026-12-28 決定 DR-0001）/' "$w/docs/design/S-22-012_送り直し.md"
expect "印の範囲だけを変えても、指す行の一覧を出す" ok "S-22-012/D-04004/7 の印を変えたのに" --base HEAD
g checkout -q -- .
sed -i 's/^- \[3\] 止める/- [3] （廃止）止めない/' "$w/docs/design/S-22-012_送り直し.md"
expect "廃止した行を指す、変えていない行は警告だけ" ok "S-22-012/D-04004/3 を廃止したのに" --base HEAD
g checkout -q -- .
expect "変えていなければ何も止めない" ok "" --base HEAD

# ---- コード側（テストの @Tag・本体コードと DDL のコメント。#63）
TAGS="$ROOT/scripts/lint/common/tag_refs.py"
tagrun() { python3 "$TAGS" "$w" "$@" 2>&1; }
mkdir -p "$w/src/test/java" "$w/src/main/java" "$w/src/main/resources/templates" "$w/db/schema"
cat > "$w/src/test/java/ATest.java" <<'JAVA'
class ATest {
    @Test
    @Tag("S-26-015/D-15001/1")
    @Tag("REQ-22001") @Tag("slow")
    void live() {}
    @Tag("S-22-012/D-04003/2")
    void abolished() {}
    @Tag("S-22-013/D-04004/7")
    void missing() {}
    @Tag("S-26-015/D-15001")
    void heading() {}
}
JAVA
cat > "$w/src/main/java/B.java" <<'JAVA'
/** 送る時（S-22-012/D-04004/7・/6）。見出しの続け S-22-012/D-04003・D-04004 */
class B {
    String s = "S-22-012/D-04004/1 // S-22-012/D-04004/2";  // 文字列の中は読まない
    // 書類の番号のない D-04004/3 は読まない
}
JAVA
printf -- '-- 表（S-22-012/D-04004/5）\nCREATE TABLE t (a int);\nCOMMENT ON COLUMN t.a IS '"'"'値の意味は S-22-012/D-04004/4'"'"';\n' > "$w/db/schema/t.sql"
printf '<!-- 画面の決まり（S-22-012/D-04004/3） -->\n<p>S-22-012/D-04004/2</p>\n' > "$w/src/main/resources/templates/a.html"
printf 'a:\n  b: 1 # 接続（S-22-012/D-04004/1）\n' > "$w/src/main/resources/application.yml"
out=$(refs to S-22-012/D-04004/7)
has "コードは設計書の行の後に出す" "$(grep -n 'S-26-015/D-15001/1\|コードで指している所' <<<"$out" | tail -1)" "コードで指している所"
has "本体コードのコメントを読む" "$out" "本体コード: 1 ファイル  src/main/java/B.java"
has "指している行を、さらにテストが指す数" "$out" "［この行を指すコード: テスト（@Tag） 1 ファイル］"
hasnt "件数とファイル名だけ（--code がなければ行を出さない）" "$out" "B.java:1"
out=$(refs to S-22-012/D-04004/7 --code)
has "--code で1か所ずつ出す" "$out" "src/main/java/B.java:1  S-22-012/D-04004/7"
out=$(refs to S-22-012/D-04004/6)
has "コメントの続け「・/6」を読む" "$out" "src/main/java/B.java"
out=$(refs to S-22-012/D-04004/1 --code)
has "yml の # コメントを読む" "$out" "src/main/resources/application.yml"
hasnt "Java の文字列の中は読まない" "$out" "B.java:3"
out=$(refs to S-22-012/D-04004/2 --code)
hasnt "html のコメントの外は読まない" "$out" "a.html"
hasnt "文字列の中の「//」はコメントにしない" "$out" "B.java:3"
out=$(refs to S-22-012/D-04004/3 --code)
has "html のコメントを読む" "$out" "src/main/resources/templates/a.html"
hasnt "書類の番号のない D-04004/3 は読まない" "$out" "B.java:4"
out=$(refs to S-22-012/D-04004/4)
has "DDL の COMMENT ON の説明を読む" "$out" "DDL: 1 ファイル  db/schema/t.sql"
out=$(refs to S-22-012/D-04004/5)
has "DDL の -- コメントを読む" "$out" "db/schema/t.sql"
out=$(refs to S-26-015/D-15001/1)
has "テストの @Tag を読む" "$out" "テスト（@Tag）: 1 ファイル  src/test/java/ATest.java"
has "見出しまでの @Tag は分けて出す" "$out" "見出しまでの参照（S-26-015/D-15001。"
out=$(refs to S-22-012/D-04004)
has "見出しを引くと、見出しまでのコメント（続けの D-04004）も出す" "$out" "見出しまで 1 か所"
refs export --out "$w/refs.json" >/dev/null
python3 - "$w/refs.json" <<'EOF2' && pass=$((pass+1)) || { fail=$((fail+1)); echo "NG: export のコード側の欄"; }
import json, sys
d = json.load(open(sys.argv[1]))
assert d["schema"] == "tazuna-refs/1" and "nodes" in d and "edges" in d
assert d["code_files"]["test"] == ["src/test/**/*.java"]
c = {(x["file"], x["to"]): x for x in d["code_refs"]}
assert c[("src/test/java/ATest.java", "S-26-015/D-15001/1")]["state"] == "live"
assert c[("src/test/java/ATest.java", "S-22-012/D-04003/2")]["state"] == "abolished"
assert c[("src/test/java/ATest.java", "S-22-013/D-04004/7")]["state"] == "missing"
h = c[("src/test/java/ATest.java", "S-26-015/D-15001")]
assert h["kind"] == "heading" and h["side"] == "test" and h["form"] == "tag" and h["line"] == 10
assert c[("db/schema/t.sql", "S-22-012/D-04004/4")]["side"] == "ddl"
assert c[("src/main/java/B.java", "S-22-012/D-04004/7")]["form"] == "comment"
assert not any(x["to"].startswith("REQ") for x in d["code_refs"])
EOF2
out=$(TAZUNA_REF_TESTS="tests/*.java" refs to S-26-015/D-15001/1)
hasnt "読むテストの場所は TAZUNA_REF_TESTS で変えられる" "$out" "ATest.java"

# Lint COMMON-023
out=$(tagrun); rc=$?
[ "$rc" -eq 0 ] && pass=$((pass+1)) || { fail=$((fail+1)); echo "NG: base がないときは @Tag で止めない: $out"; }
has "廃止した行を指す @Tag は警告（置き換え先を出す）" "$out" '@Tag("S-22-012/D-04003/2") は廃止した行を指しています（置き換え先: S-22-012/D-04003/3）'
has "ない行を指す @Tag は警告（同じ番号の書類を手がかりに出す）" "$out" '@Tag("S-22-013/D-04004/7") の行が設計書にありません（同じ番号の行がある書類: S-22-012/D-04004/7）'
hasnt "生きている行の @Tag は出さない" "$out" "S-26-015/D-15001/1"
hasnt "見出しまでの @Tag（ある見出し）は出さない" "$out" '"S-26-015/D-15001"'
hasnt "本体コードは Lint では見ない" "$out" "B.java"
g add -A && g commit -qm code
out=$(tagrun --base HEAD); rc=$?
[ "$rc" -eq 0 ] && pass=$((pass+1)) || { fail=$((fail+1)); echo "NG: テストを変えていない PR は止めない: $out"; }
sed -i 's/^- \[1\] 全額取消が成功すると/- [1] （廃止）全額取消が成功すると/' "$w/docs/design/S-26-015_片付け.md"
out=$(tagrun --base HEAD); rc=$?
[ "$rc" -eq 0 ] && pass=$((pass+1)) || { fail=$((fail+1)); echo "NG: 設計書だけを変えた PR は止めない: $out"; }
has "設計の PR で廃止した行を指す @Tag は警告" "$out" '@Tag("S-26-015/D-15001/1") は廃止した行を指しています'
out=$(refs changed --base HEAD)
has "changed はコードを設計書の行の後に出す" "$out" "### S-26-015/D-15001/1（廃止した）"
has "changed はテストのファイル名を出す" "$out" "- テスト（@Tag）: 1 ファイル  src/test/java/ATest.java"
has "changed は見出しまでの参照を分けて出す" "$out" "### S-26-015/D-15001（見出しまでの参照。"
has "changed はコードのファイル数を出す" "$out" "コードで指している所: 1 ファイル（この PR で変えたもの 0）"
g checkout -q -- .
sed -i 's/void live() {}/void live() { int x = 1; }/' "$w/src/test/java/ATest.java"
expect_tag() {
  local name="$1" want="$2" needle="$3"; shift 3
  local out rc got=ok; out=$(tagrun "$@"); rc=$?; [ "$rc" -ne 0 ] && got=ng
  if [ "$got" = "$want" ] && { [ -z "$needle" ] || grep -qF -- "$needle" <<<"$out"; }; then pass=$((pass+1)); else fail=$((fail+1)); echo "NG: $name（期待 $want・結果 $got）"; echo "$out" | head -8; fi
}
expect_tag "変えたテストのファイルの、廃止した行を指す @Tag は止める" ng 'ERROR [COMMON-023] src/test/java/ATest.java:6' --base HEAD
expect_tag "変えたテストのファイルの、ない行を指す @Tag も止める" ng '@Tag("S-22-013/D-04004/7") の行が設計書にありません' --base HEAD
sed -i 's/^- \[7\] 成功した時に/- [7] 完了にした時に/' "$w/docs/design/S-22-012_送り直し.md"
sed -i 's/送る時（/送る時が変わった（/' "$w/src/main/java/B.java"
out=$(refs changed --base HEAD)
has "changed は PR で変えたコードのファイルに印を付ける" "$out" "src/main/java/B.java（この PR で変えた）"
g checkout -q -- .
printf 'class CTest {\n    @Tag("S-22-012/D-04003/2")\n    void x() {}\n}\n' > "$w/src/test/java/CTest.java"
expect_tag "新しく足したテスト（git に入れる前）も変えたテストとして止める" ng 'ERROR [COMMON-023] src/test/java/CTest.java:2' --base HEAD
rm -f "$w/src/test/java/CTest.java"
expect_tag "変えていなければ @Tag で止めない" ok "" --base HEAD

rm -rf "$w"
echo "line-refs: ${pass} 件成功 / ${fail} 件失敗"
[ "$fail" -eq 0 ]
