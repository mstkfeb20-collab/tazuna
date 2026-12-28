#!/usr/bin/env python3
"""案を出す前に、上流と前の決定を引く。

  python3 scripts/design/decisions.py 取消 訂正 予約担当

案内役が推奨案を出す前、設計の相棒が（案）を書く前に、案の言葉で引き、食い違いがないかを確かめる
（パイロットで、上流の「結果は本システムに戻さない」に反する案を出し、人の決定として記名してしまった）。
読むもの:
- 上流（docs/upstream/*.md）: 決定の記録の表・「含めないもの」の表・業務のルール（見出しの下の行）
- 決定の記録（docs/design/decisions.md）の行。人が答えたときに案内役が DR 番号で足す
- 設計書（docs/design/S-*.md）で、人の決定・承認の印（「（名前 YYYY-MM-DD 決定 DR-0017）」「承認 DR-0018）」）が付いた行。印の DR 番号も出す
- 業務の背景（docs/domain/*.md）
言葉は1つでも当たれば出し、当たった言葉の数が多い順に並べる。
"""
import os
import re
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
# 人の決定・承認の印。「（名前 日付 決定 DR-0017）」「（名前 日付 承認 DR-0018）」「（… 業務承認 …）」。
# 印に範囲を書いてよい（「（宛先・送る時は 名前 日付 決定 DR-0017。記録しない場合は案内役の判断）」）。
# 名前は日付のすぐ前の語。Lint（scripts/lint/common/decision_marks.py、COMMON-021）も同じ式で読む
DECIDED = re.compile(r"（(?P<pre>[^（）]*?)(?P<name>[^\s（）・、。]*)\s*(?P<date>\d{4}-\d{2}-\d{2})\s*"
                     r"(?P<kind>(?:業務)?(?:決定|承認))(?P<rest>(?:[\s・、。,][^（）]*)?)）")
DR = re.compile(r"DR-\d{4}(?!\d)")
LINE_ID = re.compile(r"^-\s*\[(\d+)\]")
RECORD = os.path.join("docs", "design", "decisions.md")
RECORD_HEAD = ["番号", "日付", "決めた人", "決めたこと", "根拠（PR・issue・会話）"]
# 決定の記録のひな形（新しい案件は docs/design/decisions.md を持っている。ない案件は id_design.py scaffold が作る）
RECORD_TEMPLATE = """# 決定の記録

人（業務の担当者・案件リーダー）が答えた業務の決定と承認を、答えた直後に1行ずつ書く。書くのは案内役（`.github/skills/base-navigator/`）。設計書の人の決定・承認の印は、ここの番号を指す（「（名前 YYYY-MM-DD 決定 DR-0001）」。Lint COMMON-021 が突き合わせる）。

- 番号は DR-0001 から順に振る。行は書き換えない・消さない。決定を変えるときは新しい番号の行を足し、決めたことに「DR-0003 を置き換え」と書く
- 決めたことは、人の答えの言葉のまま書く。人が答えていない細部を足さない。一部だけ決めたときは、決めた部分だけを書く
- 決めた人は、印に書く名前と同じ1語にする。根拠は PR・issue のコメントの URL か、会話なら日付と「会話」
- 書き手のエージェントは、この表に行を足さない（案内役が人の言葉を指して頼んだときだけ、その言葉のまま足す）

| 番号 | 日付 | 決めた人 | 決めたこと | 根拠（PR・issue・会話） |
| --- | --- | --- | --- | --- |
"""
REPLACES = re.compile(r"(DR-\d{4})\s*を置き換え")


def marks(line):
    """行の中の人の決定・承認の印。[{name, date, kind, ids, text}]"""
    out = []
    for m in DECIDED.finditer(line):
        out.append({"name": m.group("name"), "date": m.group("date"), "kind": m.group("kind"),
                    "ids": DR.findall(m.group("rest")), "text": m.group(0)})
    return out


def abolished(line):
    """廃止した行（「- [n] （廃止）…」）。印を確かめない・引かない"""
    return bool(re.match(r"^-\s*\[\d+\]\s*（廃止", line))


def read_record(text):
    """決定の記録（decisions.md）の表を読む。(行の一覧, 問題の一覧)。
    行は {id, date, name, what, basis, line}。問題は (行番号, 内容)"""
    rows, problems, seen, head = [], [], {}, False
    for i, raw in enumerate(text.splitlines(), 1):
        s = raw.strip()
        if not s.startswith("|"):
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if cells and cells[0] == "番号":
            head = True
            continue
        if set(s) <= set("|-: "):
            continue
        if not head:
            problems.append((i, "表の見出しの行（| " + " | ".join(RECORD_HEAD) + " |）より前に行があります"))
            continue
        if len(cells) != len(RECORD_HEAD):
            problems.append((i, f"列が {len(cells)} 個です（{len(RECORD_HEAD)} 個: " + "・".join(RECORD_HEAD) + "。本文に | を書かない）"))
            continue
        rid, date, name, what, basis = cells
        if not re.fullmatch(r"DR-\d{4}", rid):
            problems.append((i, f"番号「{rid}」が DR-0001 の形ではありません"))
            continue
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
            problems.append((i, f"{rid} の日付「{date}」が YYYY-MM-DD の形ではありません"))
        if not name or re.search(r"\s", name):
            problems.append((i, f"{rid} の決めた人「{name}」が空か、空白を含んでいます（印の名前と同じ1語にする）"))
        if not what or not basis:
            problems.append((i, f"{rid} の決めたこと・根拠が空です"))
        if rid in seen:
            problems.append((i, f"番号 {rid} が {seen[rid]} 行目と重複しています"))
            continue
        seen[rid] = i
        rows.append({"id": rid, "date": date, "name": name, "what": what, "basis": basis, "line": i, "raw": s})
    ids = {r["id"] for r in rows}
    for r in rows:
        for old in REPLACES.findall(r["what"] + " " + r["basis"]):
            if old not in ids:
                problems.append((r["line"], f"{r['id']} が置き換える {old} が記録にありません"))
    return rows, problems


def load_record(root):
    """(行の辞書 {DR: 行}, 問題の一覧, ファイルがあるか)"""
    path = os.path.join(root, RECORD)
    if not os.path.isfile(path):
        return {}, [], False
    rows, problems = read_record(open(path, encoding="utf-8").read())
    return {r["id"]: r for r in rows}, problems, True


def replaced(rows):
    """置き換えられた DR → 置き換えた DR"""
    out = {}
    for r in rows.values():
        for old in REPLACES.findall(r["what"] + " " + r["basis"]):
            out[old] = r["id"]
    return out


def record(root):
    rows, _, _ = load_record(root)
    return [("決定の記録", f"{RECORD}:{r['line']}（{r['id']} {r['date']} {r['name']}）", f"{r['what']}（根拠: {r['basis']}）")
            for r in rows.values()]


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
            if n and DECIDED.search(line) and not abolished(line):
                ids = [i for mk in marks(line) for i in mk["ids"]]
                tag = f"（{'・'.join(ids)}）" if ids else "（DR 番号なし）"
                out.append(("設計書の人の決定", f"{inst}/{head}/{n.group(1)}{tag}", line[n.end():].strip()))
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


ORDER = {"上流の決定": 0, "上流の範囲外": 1, "決定の記録": 2, "設計書の人の決定": 3, "上流": 4, "業務の背景": 5}


def search(root, words):
    rows = []
    for kind, where, text in upstream(root) + record(root) + design(root) + domain(root):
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
