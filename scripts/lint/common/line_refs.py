"""設計書の行どうしの参照（「（S-22-012/D-04004/7）」「[6]」）を確かめる（COMMON-022）。line-refs.sh から呼ぶ。

    python3 scripts/lint/common/line_refs.py [リポジトリのルート] [--base <git ref>]

参照の読み方は scripts/design/refs.py（逆引きの道具）と同じ。外の道具（himotoki など）には頼らない。

止めること（ERROR）:
  1. 生きている行（設計書の行・モックのコメント）が、廃止した行か、ない行を指している。--base を付けたとき（CI の PR）、
     その行を PR で足した・変えたなら止める。変えていない行と、--base がないときは警告だけ（移行の猶予）
  2. --base を付けたとき: PR で足した・変えたテスト仕様（役割「テスト仕様」の書類。S-26）の行
     （テスト観点・ケース D-15001・境界値・同値クラス D-15003・結合・総合テストの観点 D-15008）が、
     確かめる設計書の行（テスト仕様でない書類の行か見出し）を指していない。同じ書類の、設計書の行を指している行を [n] で指してもよい
警告だけ出すこと:
  3. --base を付けたとき: PR で変えた・廃止した行を指している行が、同じ PR で変わっていない（一覧を出す。直すか、直さなくてよい理由を PR に書く）
  4. 設計書の行を指していないテスト仕様の行の数（変えていない行。書類ごとの数だけ）
見ないこと: 廃止した行（「- [n] （廃止…」）からの参照。参照のある文のまとまりに「廃止」「から移した」「置き換え」などがある参照
（前の行に触れているだけ）と、廃止した行が置き換え先として指している行からの参照。範囲（/6〜/8）の中ほどの番号。
決定の記録と上流の変更の提案からの参照。S-21/D-02018 のように書類の種類だけで、その種類の書類が2つ以上あるもの。
設計書の行の「S-xx-xxx/D-xxxxx/n」「D-xxxxx の [n]」がない行を指しているのは COMMON-007 が止めるので、ここでは重ねて出さない。
テストの @Tag が廃止した行・ない行を指すのは COMMON-023（tag_refs.py）が見る。
参照の書き方が決まり（harness/line-refs.md）の形でない・読めないものは COMMON-024（ref_forms.py）が見る。
参照を書かずに、同じ決まりを別の言葉で書いた行は機械ではつながらない。書き手の決まりと点検（base-design-review）で減らす。
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "design"))
import catalog  # noqa: E402
import refs  # noqa: E402

RULE = "COMMON-022"
REF = "scripts/design/refs.py・.github/agents/design-partner.agent.md（参照を書く）"
TEST_ITEMS = ("D-15001", "D-15003", "D-15008")
errors = 0


def error(where, what, why, fix):
    global errors
    errors += 1
    print(f"ERROR [{RULE}] {where}\n  内容: {what}\n  理由: {why}\n  修正: {fix}\n  参照: {REF}", file=sys.stderr)


def warn(where, what):
    print(f"WARN  [{RULE}] {where} : {what}", file=sys.stderr)


def place(nd):
    return f"{nd['file']}:{nd['line']}" + (f"（{nd['id']}）" if nd["kind"] == "line" else "")


def test_doc(root):
    cat = catalog.load(os.path.join(root, "docs", "design"))
    return (cat.doc_of_role("テスト仕様") if cat else None) or "S-26"


def main(argv):
    base = None
    if "--base" in argv:
        i = argv.index("--base")
        base = argv[i + 1]
        del argv[i:i + 2]
    root = argv[0] if argv else (os.environ.get("TAZUNA_ROOT") or os.getcwd())
    if not os.path.isdir(os.path.join(root, "docs", "design")):
        return 0
    g = refs.Graph(root, code=False)
    ch = refs.changes(root, g, base) if base else {}

    # 1. 廃止した行・ない行を指している
    for e in g.edges:
        src = g.nodes.get(e["from"], {})
        if e["kind"] not in ("line", "heading") or e["state"] not in ("abolished", "missing"):
            continue
        if src.get("kind") not in ("line", "place") or src["file"].startswith("docs/proposals/"):
            continue
        if e["history"] or e["inner"]:
            continue
        if e["state"] == "missing" and src["kind"] == "line" and e["form"] in ("full", "local"):
            continue  # COMMON-007 が止める
        changed = ch.get(e["from"]) in ("足した", "変えた", "印を変えた")
        target = g.nodes.get(e["to"])
        if e["state"] == "abolished":
            succ = target.get("successors") or []
            what = f"{e['to']} は廃止した行です" + (f"（置き換え先: {'・'.join(succ)}）" if succ else "")
            fix = (f"置き換え先の行（{'・'.join(succ)}）を指すように直してください" if succ else
                   f"{e['to']} の廃止の理由を読み、今の決まりの行を指すように直すか、参照を外してください")
            why = "廃止した決まりを根拠にした行は、決まりが変わったのに古いまま残ったおそれがあります（直し漏れ）"
        else:
            what = f"{e['to']} という{'見出し' if e['kind'] == 'heading' else '行'}がありません"
            fix = ("番号を直してください。同じ書類の行は「D-04004/7」、別の書類の行は「S-22-012/D-04004/7」と書きます"
                   "（「D-04004/7」は本文のある書類の行と読みます。別の書類なら書類の番号を付けてください）")
            why = "ない行を指していると、どの決まりから出た行か辿れません"
        if changed:
            error(place(src), f"{e['from']} が指している " + what, why, fix)
        else:
            warn(place(src), f"指している {what}（移行の猶予。この行を変える PR では止まります）。{fix}")

    # 3. 変えた・廃止した行を指しているのに、同じ PR で変わっていない行
    if base:
        for oid, st, rows in refs.citers_of_changes(g, ch):
            left = [e for e, cst in rows if not cst]
            if not left:
                continue
            nd = g.nodes.get(oid) or {}
            where = place(nd) if nd else oid
            verb = {"印を変えた": "の印を変えた", "置き換えた": "を置き換えた"}.get(st, "を" + st)
            warn(where, f"{oid} {verb}のに、それを指している {len(left)} 件がこの PR で変わっていません: "
                 + "、".join(e["from"] for e in left[:12]) + ("…" if len(left) > 12 else "")
                 + "。同じ決まりから出た行です。1件ずつ読み、直すか、直さなくてよい理由を PR に書いてください"
                 + f"（一覧は python3 scripts/design/refs.py changed --base {base}）")

    # 2・4. テスト仕様の行は、確かめる設計書の行を指す
    tdoc = test_doc(root)
    lines = {i: nd for i, nd in g.nodes.items() if nd["kind"] == "line" and i.startswith(tdoc + "-")
             and nd["item"] in TEST_ITEMS and not nd["abolished"]}
    out = {}
    for e in g.edges:
        if e["kind"] in ("line", "heading") and e["state"] != "missing":
            out.setdefault(e["from"], set()).add(e["to"])
    grounded = {i for i in lines if any(not t.startswith(tdoc + "-") for t in out.get(i, ()))}
    while True:  # 設計書の行を指している同じ書類の行を指すものも数える
        more = {i for i in lines if i not in grounded and out.get(i, set()) & grounded}
        if not more:
            break
        grounded |= more
    loose = {}
    for i in sorted(set(lines) - grounded):
        if ch.get(i) in ("足した", "変えた"):
            nd = lines[i]
            error(place(nd), f"テスト仕様の行 {i} が、確かめる設計書の行を指していません",
                  "どの決まりを確かめる行か辿れないと、決まりを変えたときにこのテストの行が直し漏れます",
                  "行の終わりに、確かめる設計書の行を「（S-22-012/D-04004/7）」の形で書いてください（いくつかなら「、」で並べる。"
                  "人の決定から来た行は、その決まりを書いた設計書の行を指す）")
        else:
            loose.setdefault(i.split("/")[0], 0)
            loose[i.split("/")[0]] += 1
    if loose:
        warn(f"docs/design（{tdoc}）", f"確かめる設計書の行を指していないテスト仕様の行が {sum(loose.values())} 行あります（"
             + "、".join(f"{k} {v} 行" for k, v in sorted(loose.items())) + "）。移行の猶予。この行を変える PR では止まります")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
