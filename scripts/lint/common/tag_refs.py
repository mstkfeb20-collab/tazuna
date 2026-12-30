"""テストの @Tag が指す設計書の行が、廃止した行・ない行でないかを確かめる（COMMON-023）。tag-refs.sh から呼ぶ。

    python3 scripts/lint/common/tag_refs.py [リポジトリのルート] [--base <git ref>]

読み方は scripts/design/code_refs.py（report.py と同じ部品）、行があるか・廃止したかは scripts/design/refs.py。
読むテストは TAZUNA_REF_TESTS（既定 "src/test/**/*.java"）。値の全体が「S-xx-xxx/D-xxxxx/n」か「S-xx-xxx/D-xxxxx」の @Tag だけ。

警告（WARN）: @Tag が廃止した行・ない行・ない見出しを指している。
止める（ERROR）: --base を付けたとき（CI の PR）、そのテストのファイルを PR で変えた（足した）なら止める。
  設計を先に直して実装が後から追う進め方なので、設計書だけを変えた PR では止めない（設計の PR で廃止した行を指すテストは、
  実装の PR で直す。それまでは警告に出る）。
設計書の行どうしの参照は COMMON-022（line_refs.py）、@Tag の値が書く形でない（続けを書いた・桁が違う）のは COMMON-024（ref_forms.py）が見る。本体コード・DDL のコメントは見ない（refs.py to・changed で出す）。
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "design"))
import code_refs  # noqa: E402
import refs  # noqa: E402

RULE = "COMMON-023"
REF = "scripts/design/code_refs.py・AGENTS.md（@Tag の付け方）"
errors = 0


def error(where, what, why, fix):
    global errors
    errors += 1
    print(f"ERROR [{RULE}] {where}\n  内容: {what}\n  理由: {why}\n  修正: {fix}\n  参照: {REF}", file=sys.stderr)


def warn(where, what):
    print(f"WARN  [{RULE}] {where} : {what}", file=sys.stderr)


def same_number(g, to):
    """同じ見出しの番号・同じ行の番号を持つ、ほかの書類の行（書類の番号の書き違いの手がかり。読み替えはしない）"""
    doc, rest = to.split("/", 1)
    return sorted(i for i, nd in g.nodes.items() if nd["kind"] in ("line", "heading") and i.split("/", 1)[1:] == [rest]
                  and nd.get("doc") != doc and not nd.get("abolished"))


def main(argv):
    base = None
    if "--base" in argv:
        i = argv.index("--base")
        base = argv[i + 1]
        del argv[i:i + 2]
    root = argv[0] if argv else (os.environ.get("TAZUNA_ROOT") or os.getcwd())
    if not os.path.isdir(os.path.join(root, "docs", "design")):
        return 0
    g = refs.Graph(root)
    mine = refs.changed_files(root, base) if base else set()
    bad = {}
    for c in g.code:
        if c["side"] == "test" and c["state"] in ("abolished", "missing"):
            bad.setdefault((c["file"], c["to"]), []).append(c)
    for (f, to), rows in sorted(bad.items()):
        c = rows[0]
        where = f"{f}:{','.join(str(r['line']) for r in rows)}"
        if c["state"] == "abolished":
            succ = g.nodes[to].get("successors") or []
            what = f'@Tag("{to}") は廃止した行を指しています' + (f"（置き換え先: {'・'.join(succ)}）" if succ else "")
            fix = (f"置き換え先の行（{'・'.join(succ)}）を確かめるテストなら @Tag を直し、期待値も今の行に合わせてください" if succ else
                   f"{to} の廃止の理由を読み、今の行を確かめるように直すか、テストが要らなくなったなら理由を PR に書いて外してください")
            why = "廃止した決まりを確かめるテストは、設計が変わったのに実装とテストが古いまま残ったおそれがあります（直し漏れ）"
        else:
            other = same_number(g, to)
            what = f'@Tag("{to}") の{"見出し" if c["kind"] == "heading" else "行"}が設計書にありません' + (
                f"（同じ番号の{'見出し' if c['kind'] == 'heading' else '行'}がある書類: {'・'.join(other[:5])}）" if other else "")
            fix = "テスト仕様の行 ID（S-26-xxx/D-15001/n など）を確かめて直してください。書類の番号の書き違いが多いです"
            why = "ない行を指していると、テストがどの決まりを確かめているか辿れず、決まりを変えたときに直し漏れます"
        if f in mine:
            error(where, what, why, fix)
        else:
            warn(where, f"{what}（実装が設計に追いつくまでの猶予。このテストのファイルを変える PR では止まります）。{fix}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
