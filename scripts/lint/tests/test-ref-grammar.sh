#!/usr/bin/env bash
# 行の参照の決まり（harness/line-refs.md）と読む部品（scripts/design/code_refs.py）がずれていないか、
# と Lint COMMON-024（ref_forms.py）の自己テスト。決まりの文書の表の例を、そのまま部品に流して確かめる。
set -u
ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
pass=0; fail=0

# ---- 決まりの文書の表と部品
out=$(python3 - "$ROOT" <<'EOF'
import os, re, sys
root = sys.argv[1]
sys.path.insert(0, os.path.join(root, "scripts", "design"))
import code_refs as c

doc = open(os.path.join(root, c.GRAMMAR_DOC), encoding="utf-8").read()
INST, HERE, TYPES = "S-22-015", "D-04003", {"S-20": ["S-20-001"]}
ok = ng = 0


def table(title):
    """見出し title の下の表の行（見出しの行と区切りの行を除く）。[[セル]]"""
    m = re.search(r"^## " + re.escape(title) + r"\n(.*?)(?=^## |\Z)", doc, re.S | re.M)
    assert m, f"文書に「## {title}」がない"
    rows = [l for l in m.group(1).splitlines() if l.startswith("|")][2:]
    assert rows, f"「{title}」の表がない"
    return [[x.strip() for x in l.strip().strip("|").split(" | ")] for l in rows]


def code(cell):
    m = re.fullmatch(r"`(.+)`", cell)
    assert m, f"例が `…` で囲まれていない: {cell}"
    return m.group(1)


def target(r):
    if r["kind"] == "dr":
        return r["dr"]
    doc = TYPES.get(r["doc"], [r["doc"]])[0] if r["doc"] and len(r["doc"]) == 4 else r["doc"]
    return f"{doc}/{r['item']}" + (f"/{r['num']}" if r["num"] else "")


def uniq(xs):
    out = []
    for x in xs:
        if x not in out:
            out.append(x)
    return out


def read_design(text):
    return uniq(target(r) for r in c.parse(text, INST, HERE, brackets=True) if r["doc"] or r["kind"] == "dr")


def where_of(text):
    if text.startswith("@Tag("):
        return "tag"
    return "comment" if text.startswith(("//", "/*", "--", "<!--")) else "design"


def ext(text):
    return ".sql" if text.startswith("--") else ".html" if text.startswith("<!--") else ".java"


def read_code(text):
    if text.startswith("@Tag("):
        return uniq(v for _, v, _ in c.tags(text))
    return uniq(v for _, v, _ in c.comment_refs(text + "\n", "x" + ext(text)))


def check_code(text):
    """コードの例の、Lint と同じ見分け方（@Tag は値、コメントはコメントの中）"""
    if text.startswith("@Tag("):
        return [o for m in c.TAG_RE.finditer(text) for o in c.check(m.group(1), "tag", TYPES)]
    t = text + "\n"
    return [o for s, e in c.comments(t, "x" + ext(text)) for o in c.check(t[s:e], "comment", TYPES)]


def check_any(text):
    return c.check(text, "design", TYPES) if where_of(text) == "design" else check_code(text)


def expect(name, cond, detail=""):
    global ok, ng
    if cond:
        ok += 1
    else:
        ng += 1
        print(f"NG: {name} {detail}")


for kind, ex, want in table("書く形（設計書・モック・決定の記録・提案）"):
    t = code(ex)
    got = read_design(t)
    expect(f"書く形「{t}」の読む先", got == want.split(), f"（文書 {want}・部品 {' '.join(got)}）")
    expect(f"書く形「{t}」は Lint に出ない", not c.check(t, "design", TYPES), str(c.check(t, "design", TYPES)))

for kind, ex, want in table("書く形（コード）"):
    t = code(ex)
    got = read_code(t)
    expect(f"コードの書く形「{t}」の読む先", got == want.split(), f"（文書 {want}・部品 {' '.join(got)}）")
    expect(f"コードの書く形「{t}」は Lint に出ない", not check_code(t), str(check_code(t)))

READS = {"読む", "違う読み方", "読まない"}
for ex, where, why, fixed, now in table("使わない形"):
    t, f = code(ex), code(fixed)
    expect(f"使わない形「{t}」の場所", {"設計書": "design", "コード": "comment", "@Tag": "tag"}.get(where) == where_of(t), where)
    found = check_any(t)
    expect(f"使わない形「{t}」を Lint が出す", bool(found))
    expect(f"使わない形「{t}」の直した形「{f}」は Lint に出ない", not check_any(f), str(check_any(f)))
    fixes = [o["fix"] for o in found if o["fix"]]
    if fixes:  # 部品が直した形の案を出すなら、文書の直した形と同じ
        shown = " ".join(fixes) if where_of(t) == "tag" else t[:found[0]["start"]] + fixes[0] + t[found[0]["end"]:]
        if where_of(t) == "tag" and not fixes[0].startswith("@Tag("):
            shown = f'@Tag("{fixes[0]}")'
        expect(f"使わない形「{t}」の直した形の案", shown == f, f"（文書 {f}・部品 {shown}）")
    expect(f"使わない形「{t}」の今の読み方の欄", now in READS, now)
    rd = read_design if where_of(t) == "design" else read_code
    a, b = rd(t), rd(f)
    if now == "読む":
        expect(f"使わない形「{t}」は直した形と同じに読む", a == b, f"（{a}・{b}）")
    elif now == "違う読み方":
        expect(f"使わない形「{t}」は直した形と違う読み方", a and a != b, f"（{a}・{b}）")
    else:
        expect(f"使わない形「{t}」は読まない", not a, str(a))

for ex, what in table("参照ではないもの"):
    t = code(ex)
    for w in ("design", "comment"):
        expect(f"参照ではない「{t}」は Lint に出ない（{w}）", not c.check(t, w, TYPES), str(c.check(t, w, TYPES)))
    expect(f"参照ではない「{t}」を読まない", not [r for r in c.parse(t, INST, HERE, brackets=True) if r["kind"] != "dr"])

# 文の中の参照ではないものをまとめて（文書の表の外の言い方）
prose = ("E-00021 のメッセージを出し、M-00011 を送る。J180 は R-04 を作る（IF-31・SC-06・REQ-22001）。2026-12-30 決定 DR-0001。"
         "テスト仕様（S-26）の D-15001 に足す。S-22-012 を直す。HTTP/1.1・UTF-8/16・ISO-8601。")
for v in ("REQ-22001", "slow", "E-00021", "IF-31"):
    expect(f"行 ID でない @Tag「{v}」は出さない", not c.check(v, "tag"))
expect("文の中の参照ではないもの", not c.check(prose) and not c.check(prose, "comment"), str(c.check(prose)))
print(f"__COUNT__ {ok} {ng}")
EOF
)
echo "$out" | grep -v '^__COUNT__'
read -r _ a b <<<"$(grep '^__COUNT__' <<<"$out")"
pass=$((pass + ${a:-0})); fail=$((fail + ${b:-1}))

# ---- Lint COMMON-024（一時的な git リポジトリで、PR で足した・変えた行は止め、前からある行は警告）
PY="$ROOT/scripts/lint/common/ref_forms.py"
w=$(mktemp -d); mkdir -p "$w/docs/design/mock" "$w/docs/proposals" "$w/src/test/java" "$w/src/main/java" "$w/db/schema"
g() { git -C "$w" -c user.email=t@t -c user.name=t "$@"; }
run() { python3 "$PY" "$w" "$@" 2>&1; }
expect() {
  local name="$1" want="$2" needle="$3"; shift 3
  local out rc got=ok; out=$(run "$@"); rc=$?; [ "$rc" -ne 0 ] && got=ng
  if [ "$got" = "$want" ] && { [ -z "$needle" ] || grep -qF -- "$needle" <<<"$out"; }; then pass=$((pass+1)); else fail=$((fail+1)); echo "NG: $name（期待 $want・結果 $got）"; echo "$out" | head -8; fi
}
hasnt() { if grep -qF -- "$3" <<<"$2"; then fail=$((fail+1)); echo "NG: $1（「$3」がある）"; echo "$2" | head -8; else pass=$((pass+1)); fi; }
cat > "$w/docs/design/S-22-015_片付け.md" <<'EOF'
# S-22-015 処理設計書：片付け

## D-04003 業務のルール
- [1] 片付けは毎時（S-22-012/D-04004/7・/8、S-20/D-05014/2）
- [2] 古い書き方の続け S-22-012/D-04004/4・5
- [3] 参照ではないもの E-00021・M-00011・J180・R-04・IF-31・SC-06・2026-12-30（Masato 2026-12-28 決定 DR-0001）
EOF
printf '# S-20-001 データモデル設計書\n\n## D-05014 方針\n- [2] 方針\n' > "$w/docs/design/S-20-001_データ.md"
printf '<!-- 根拠（S-22-012／D-04004／7） -->\n<p>S-22-012／D-04004／7</p>\n' > "$w/docs/design/mock/SC-06.html"
printf '# 提案\n\n| D18 | 全額取消（S-22-012/D-4004/7） |\n' > "$w/docs/proposals/p.md"
cat > "$w/src/test/java/ATest.java" <<'EOF'
class ATest {
    @Tag("S-26-015/D-15001/3・/4")
    @Tag("S-26-015/D-15001/1") @Tag("REQ-22001") @Tag("slow")
    void a() {}
    // テストのコメントは読まない（D-06007/2）
}
EOF
printf '/** ロックの順（D-06007/2）。S-11-001/D-06007/2〜4 */\nclass B { String s = "D-06007/9"; }\n' > "$w/src/main/java/B.java"
printf -- '-- 表（S-22-012 / D-04004/5）\nCREATE TABLE t (a int);\n' > "$w/db/schema/t.sql"

out=$(run); rc=$?
[ "$rc" -eq 0 ] && pass=$((pass+1)) || { fail=$((fail+1)); echo "NG: base がないときは止めない: $out"; }
has() { if grep -qF -- "$3" <<<"$2"; then pass=$((pass+1)); else fail=$((fail+1)); echo "NG: $1（「$3」がない）"; echo "$2" | head -8; fi; }
has "書類の種類だけは警告し、直した形を出す" "$out" '「S-20/D-05014/2」は行の参照の書く形になっていません'
has "書類の種類だけの直した形は、その種類の書類が1つならその書類" "$out" '「S-20-001/D-05014/2」と書いてください'
has "「/」のない続けは警告" "$out" 'S-22-015_片付け.md:5 : 「S-22-012/D-04004/4・5」'
has "モックのコメントの全角の「／」" "$out" 'docs/design/mock/SC-06.html:1 : 「S-22-012／D-04004／7」'
hasnt "モックのコメントの外は見ない" "$out" 'SC-06.html:2'
has "提案の桁の違い" "$out" 'docs/proposals/p.md:3 : 「S-22-012/D-4004/7」'
has "続けを書いた @Tag は、分けた形を出す" "$out" '「@Tag("S-26-015/D-15001/3") @Tag("S-26-015/D-15001/4")」と書いてください'
hasnt "決まりの形の @Tag・行 ID でない @Tag は出さない" "$out" 'REQ-22001'
hasnt "テストのコメントは見ない（テストは @Tag だけ読む）" "$out" 'ATest.java:5'
has "本体コードのコメントの、書類の番号のない参照" "$out" 'src/main/java/B.java:1 : 「D-06007/2」'
hasnt "本体コードの文字列は見ない" "$out" 'D-06007/9'
has "DDL のコメントの空白" "$out" 'db/schema/t.sql:1 : 「S-22-012 / D-04004/5」'
hasnt "参照ではないものは出さない" "$out" 'E-00021'
hasnt "決まりの形の参照は出さない" "$out" 'S-22-012/D-04004/7・/8」'

g init -q && g add -A && g commit -qm base
expect "変えていない行は、base を付けても警告だけ" ok "WARN  [COMMON-024]" --base HEAD
sed -i 's/^- \[1\] 片付けは毎時/- [1] 片付けは毎時ちょうど/' "$w/docs/design/S-22-015_片付け.md"
expect "変えた行の書類の種類だけの参照は止める" ng 'ERROR [COMMON-024] docs/design/S-22-015_片付け.md:4' --base HEAD
out=$(run --base HEAD)
hasnt "変えていない行は止めない" "$out" 'ERROR [COMMON-024] docs/design/S-22-015_片付け.md:5'
g checkout -q -- .
printf '%s\n' '- [4] 足した行 S-22-012/D-04004/1、/2' >> "$w/docs/design/S-22-015_片付け.md"
expect "足した行の「、/2」は止める" ng '「S-22-012/D-04004/1・/2」と書いてください' --base HEAD
g checkout -q -- .
printf '%s\n' '- [4] 足した行 S-22-012/D-04004/1・/2、S-13-001/D-10001 の [3]' >> "$w/docs/design/S-22-015_片付け.md"
expect "足した行が決まりの形なら止めない" ok "" --base HEAD
g checkout -q -- .
printf 'class CTest {\n    @Tag("D-15001/3")\n    void x() {}\n}\n' > "$w/src/test/java/CTest.java"
expect "新しく足したテスト（git に入れる前）の @Tag も止める" ng 'ERROR [COMMON-024] src/test/java/CTest.java:2' --base HEAD
rm -f "$w/src/test/java/CTest.java"
sed -i 's/class B {/class B { int n;/' "$w/src/main/java/B.java"
expect "同じファイルの別の行を変えただけなら、前からある行は警告だけ" ok "WARN  [COMMON-024] src/main/java/B.java:1" --base HEAD
g checkout -q -- .
rm -rf "$w/docs/design"
expect "設計書のフォルダがなければ何もしない" ok "" --base HEAD

rm -rf "$w"
echo "ref-grammar: ${pass} 件成功 / ${fail} 件失敗"
[ "$fail" -eq 0 ]
