#!/usr/bin/env python3
"""案を出す前に、上流と前の決定を引く。

  python3 scripts/design/decisions.py 取消 訂正 予約担当

案内役が推奨案を出す前、設計の相棒が（案）を書く前に、案の言葉で引き、食い違いがないかを確かめる
（パイロットで、上流の「結果は本システムに戻さない」に反する案を出し、人の決定として記名してしまった）。
読むもの:
- 上流（docs/upstream/*.md）: 決定の記録の表・「含めないもの」の表・業務のルール（見出しの下の行）
- 設計書（docs/design/S-*.md）で、人の決定・承認の印（「（名前 YYYY-MM-DD 決定）」「承認）」）が付いた行
- 業務の背景（docs/domain/*.md）
言葉は1つでも当たれば出し、当たった言葉の数が多い順に並べる。
"""
import os
import re
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DECIDED = re.compile(r"（[^（）]*\d{4}-\d{2}-\d{2}[^（）]*(決定|承認)）")
LINE_ID = re.compile(r"^-\s*\[(\d+)\]")


def upstream(root):
    out = []
    folder = os.path.join(root, "docs", "upstream")
    if not os.path.isdir(folder):
        return out
    for name in sorted(os.listdir(folder)):
        if not name.endswith(".md"):
            continue
        sec, kind = "", "上流"
        for i, raw in enumerate(open(os.path.join(folder, name), encoding="utf-8"), 1):
            line = raw.rstrip("\n")
            if line.startswith("#"):
                sec = line.lstrip("# ").strip()
                kind = "上流の決定" if "決定" in sec else "上流"
                continue
            if line.startswith("| 含めないもの"):
                kind = "上流の範囲外"
                continue
            if not line.strip() or set(line.strip()) <= set("|- "):
                continue
            out.append((kind, f"docs/upstream/{name}:{i}（{sec}）", line.strip()))
    return out


def design(root):
    out = []
    folder = os.path.join(root, "docs", "design")
    if not os.path.isdir(folder):
        return out
    for name in sorted(os.listdir(folder)):
        if not (name.startswith("S-") and name.endswith(".md")):
            continue
        inst = name.split("_")[0]
        head = ""
        for raw in open(os.path.join(folder, name), encoding="utf-8"):
            line = raw.rstrip("\n")
            m = re.match(r"^##\s+(D-\d{5})", line)
            if m:
                head = m.group(1)
                continue
            n = LINE_ID.match(line)
            if n and DECIDED.search(line) and "（廃止" not in line[:12]:
                out.append(("設計書の人の決定", f"{inst}/{head}/{n.group(1)}", line[n.end():].strip()))
    return out


def domain(root):
    out = []
    folder = os.path.join(root, "docs", "domain")
    if not os.path.isdir(folder):
        return out
    for name in sorted(os.listdir(folder)):
        if name.endswith(".md"):
            for i, raw in enumerate(open(os.path.join(folder, name), encoding="utf-8"), 1):
                s = raw.strip()
                if s.startswith(("-", "|")) and len(s) > 3:
                    out.append(("業務の背景", f"docs/domain/{name}:{i}", s))
    return out


ORDER = {"上流の決定": 0, "上流の範囲外": 1, "設計書の人の決定": 2, "上流": 3, "業務の背景": 4}


def search(root, words):
    rows = []
    for kind, where, text in upstream(root) + design(root) + domain(root):
        hit = sum(1 for w in words if w in text)
        if hit:
            rows.append((-hit, ORDER.get(kind, 9), kind, where, text))
    rows.sort()
    return rows


def main(argv):
    if not argv:
        print(__doc__.strip())
        return 2
    rows = search(ROOT if not os.environ.get("TAZUNA_ROOT") else os.environ["TAZUNA_ROOT"], argv)
    if not rows:
        print(f"当たりなし（{' '.join(argv)}）。言い換えでも引く（例: 取消・キャンセル、入金・振込）")
        return 0
    for _, _, kind, where, text in rows[:40]:
        print(f"[{kind}] {where}\n    {text[:300]}")
    if len(rows) > 40:
        print(f"…ほか {len(rows) - 40} 件（言葉を足して絞る）")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
