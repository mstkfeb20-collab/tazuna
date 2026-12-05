"""設計書に残っている「未決」の行（本文に「未決」「要確認」「TBD」など決まっていない部分がある行）を一覧にする。

    python3 scripts/design/undecided.py          # issue に結んでいない行（宙に浮いている行）だけ
    python3 scripts/design/undecided.py --all    # issue に結んだ行も含める

設計の相棒が「未決の行を片付けて」と頼まれたときの材料。相棒はこの一覧をまとまりに分け、進め方の案を出し、
行ごとに（案）・【業務の決定】の issue・自分で決める・後で決める issue に結ぶ、のどれかにする
（.github/agents/design-partner.agent.md の「未決の行を片付ける」）。

行が issue に結ばれているとは、本文に issue 番号（#37 など）があること。書き方は「（後で決める: #37）」。
設計工程の出口（一括）は、結んでいない行が 0 件であることを条件にする（harness/quality.md）。
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.environ.get("TAZUNA_ROOT") or os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
import catalog  # noqa: E402

DESIGN = os.path.join(ROOT, "docs", "design")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--all", action="store_true", help="issue に結んだ行も含める")
    ap.add_argument("--design", default=DESIGN)
    a = ap.parse_args()
    if not os.path.isfile(os.path.join(a.design, catalog.SNAPSHOT)):
        print("ID設計.md がありません")
        return 0
    rows = catalog.undecided_lines(a.design)
    loose = [r for r in rows if not r[3]]
    shown = rows if a.all else loose
    doc = None
    for lid, item, text, issues in shown:
        inst = lid.split("/")[0]
        if inst != doc:
            print(f"\n## {inst}")
            doc = inst
        mark = ("（" + "・".join(f"#{n}" for n in issues) + "）") if issues else ""
        print(f"- {lid} {item}{mark}: {text}")
    print(f"\n未決の行 {len(rows)} 行（issue に結んでいない {len(loose)} 行）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
