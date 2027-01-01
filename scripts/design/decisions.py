#!/usr/bin/env python3
"""案を出す前に、上流と前の決定を引く。

  python3 scripts/design/decisions.py 取消 訂正 予約担当
  python3 scripts/design/decisions.py marks [--diff 比べる元] [--all]   # 印の行と、指す決定の記録の「決めたこと」を並べる

案内役が推奨案を出す前、設計の相棒が（案）を書く前に、案の言葉で引き、食い違いがないかを確かめる
（パイロットで、上流の「結果は本システムに戻さない」に反する案を出し、人の決定として記名してしまった）。
読むもの:
- 上流（docs/upstream/*.md）: 決定の記録の表・「含めないもの」の表・業務のルール（見出しの下の行）
- 決定の記録（docs/design/decisions.md）の行。人が答えたときに案内役が DR 番号で足す
- 設計書（docs/design/S-*.md）で、人の決定・承認の印（「（名前 YYYY-MM-DD 決定 DR-0017）」「承認 DR-0018）」）が付いた行。印の DR 番号も出す
- 業務の背景（docs/domain/*.md）
言葉は1つでも当たれば出し、当たった言葉の数が多い順に並べる。

marks（#69）: 人の決定・承認の印の範囲が、記録の言葉より広くなっていないかを見比べる材料を出す。止めない（Lint は範囲を見ない）。
  比べる元（--diff。省くと DESIGN_BASE_REF か origin/main か main）から足した・変えた・印を変えた行のうち、印のある行ごとに、
  行ID・行の本文・印・指す DR の「決めたこと」を1つのまとまりで並べる。--all なら印のある行すべて。DR 番号のない印の行も並べる。
  「記録にない言葉」は目安: 行の本文（印と行の参照を除く）のうち、DR の文に同じ3文字の並びが1つもない部分を出すだけの、
  単純な比べ方。言い換えも出るし、同じ言葉で範囲が広い場合は出ない。読んで確かめるのは人と案内役。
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
    """行の中の人の決定・承認の印。[{name, date, kind, ids, text, scope}]。scope は印に書いた範囲（「宛先・送る時は」）"""
    out = []
    for m in DECIDED.finditer(line):
        out.append({"name": m.group("name"), "date": m.group("date"), "kind": m.group("kind"),
                    "ids": DR.findall(m.group("rest")), "text": m.group(0),
                    "scope": m.group("pre").strip()})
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


# ---------------------------------------------------------------- marks（印の行と決定の記録を並べる）

NGRAM = 4
PUNCT = set("、。，,.・（）()「」『』〔〕［］[]：:／/＝=ー-〜~…　 \t")
LINE_REF = re.compile(r"S-\d{2}-\d{3}/D-\d{5}(?:/\d+)?|D-\d{5}(?:/\d+)?|\[\d+\]|DR-\d{4}")


def _coverage(text, record_text, n=NGRAM):
    """text の文字ごとに、record_text にある n 文字の並びに入るか。句読点・括弧・空白と行の参照は比べない（None）"""
    t = LINE_REF.sub(lambda m: "\0" * len(m.group(0)), text)
    rec = "".join(ch for ch in record_text if ch not in PUNCT and not ch.isspace())
    idx = [i for i, ch in enumerate(t) if ch != "\0" and ch not in PUNCT and not ch.isspace()]
    body = "".join(t[i] for i in idx)
    cov = [None] * len(t)
    for i in idx:
        cov[i] = False
    for k in range(len(body) - n + 1):
        if body[k:k + n] in rec:
            for j in range(k, k + n):
                cov[idx[j]] = True
    return cov


def not_in_record(text, record_text, n=NGRAM):
    """text のうち、record_text に同じ n 文字の並びが1つもない部分。(言葉の一覧（2文字以上）, 印を付けた本文)。
    印を付けた本文は、その部分を［］で囲む（1文字でも）。単純な目安"""
    cov = _coverage(text, record_text, n)
    words, cur, shown, open_ = [], "", "", False
    for ch, c in zip(text, cov):
        if c is False:
            if not open_:
                shown += "［"
                open_ = True
            shown += ch
            cur += ch
            continue
        if c is True or (c is None and ch not in PUNCT and not ch.isspace()):  # 比べた所か行の参照で切る
            if open_:
                shown += "］"
                open_ = False
            if len(cur) >= 2 and cur not in words:
                words.append(cur)
            cur = ""
        elif open_:  # 句読点・括弧は、前後が違う所なら続けて囲む（言葉はここで切る）
            if len(cur) >= 2 and cur not in words:
                words.append(cur)
            cur = ""
            shown += ch
            continue
        shown += ch
    if open_:
        shown += "］"
    if len(cur) >= 2 and cur not in words:
        words.append(cur)
    shown = re.sub(r"([%s]+)］" % re.escape("".join(PUNCT)), r"］\1", shown)
    return words, shown


def marked_lines(root, base=None):
    """印のある行。[(行ID, 変わり方, 本文)]。base があれば、base から足した・変えた・印を変えた行だけ"""
    import refs
    graph = refs.Graph(root, code=False)
    states = refs.changes(root, graph, base) if base else None
    out = []
    for lid, nd in sorted(graph.nodes.items()):
        if nd["kind"] != "line" or nd["abolished"] or not DECIDED.search(nd["text"]):
            continue
        if states is not None and states.get(lid) not in ("足した", "変えた", "印を変えた"):
            continue
        out.append((lid, states.get(lid) if states else None, nd["text"]))
    return out


def marks_report(root, base=None):
    rows, _, exists = load_record(root)
    repl = replaced(rows)
    lines = marked_lines(root, base)
    head = (f"{base} から足した・変えた・印を変えた行のうち、人の決定・承認の印がある行" if base else "人の決定・承認の印がある行（すべて）")
    out = [f"# {head}: {len(lines)} 行",
           "# 見比べる材料（止めない）。行の本文が、印の指す DR の「決めたこと」より広くないかを、1行ずつ読んで確かめる。",
           "# 広ければ、行を分けるか、印に範囲を書く（「（宛先は 名前 日付 決定 DR-0017。再送は案内役の判断）」）。",
           f"# 「記録にない言葉」は、DR の文に同じ{NGRAM}文字の並びがない部分を出すだけの目安（言い換えも出る。出なくても範囲が合うとは限らない）"]
    if not exists:
        out.append(f"# 決定の記録（{RECORD}）がありません")
    none = []
    for lid, state, text in lines:
        ms = marks(text)
        ids = [i for mk in ms for i in mk["ids"]]
        if not ids:
            none.append((lid, state, text, ms))
            continue
        body = text
        for mk in ms:
            body = body.replace(mk["text"], "")
        out.append("")
        out.append(f"== {lid}" + (f"（{state}）" if state else ""))
        out.append(f"  行: {body.strip()}")
        for mk in ms:
            out.append(f"  印: {mk['text']}" + (f"　← 範囲「{mk['scope']}」" if mk["scope"] else "　← 範囲の書きなし（行全体が決定）"))
        texts = []
        for i in ids:
            r = rows.get(i)
            if r is None:
                out.append(f"  {i}: 決定の記録にありません")
                continue
            note = f"（{repl[i]} で置き換え）" if i in repl else ""
            out.append(f"  {i}（{r['date']} {r['name']}）{note}: {r['what']}")
            texts.append(r["what"])
        if texts:
            extra, shown = not_in_record(body.strip(), " ".join(texts))
            out.append("  記録にない言葉（目安）: " + ("・".join(f"「{w}」" for w in extra) if extra else "なし"))
            if "［" in shown:
                out.append(f"  行（記録にない所を［］で囲む）: {shown}")
    if none:
        out.append("")
        out.append(f"# DR 番号のない印: {len(none)} 行（決定の記録に行を足して番号を付ける。PR で足した・変えた行なら Lint COMMON-021 が止める）")
        for lid, state, text, ms in none:
            t = text.strip()
            out.append(f"== {lid}" + (f"（{state}）" if state else "") + f": {t[:100]}" + ("…" if len(t) > 100 else ""))
    return "\n".join(out)


def main_marks(argv, root):
    import argparse
    ap = argparse.ArgumentParser(prog="decisions.py marks", description="印の行と、指す決定の記録の「決めたこと」を並べる（止めない）")
    ap.add_argument("--diff", metavar="BASE", help="比べる元（既定 DESIGN_BASE_REF・origin/main・main の順にあるもの）")
    ap.add_argument("--all", action="store_true", help="印のある行すべて（比べる元を使わない）")
    a = ap.parse_args(argv)
    base = None
    if not a.all:
        import subprocess
        for b in ([a.diff] if a.diff else [os.environ.get("DESIGN_BASE_REF"), "origin/main", "main"]):
            if b and subprocess.run(["git", "-C", root, "rev-parse", "--verify", "-q", b + "^{commit}"],
                                    capture_output=True).returncode == 0:
                base = b
                break
        if base is None:
            print(f"比べる元が見つかりません（{a.diff or 'origin/main・main'}）。--diff 比べる元 か --all を付けてください", file=sys.stderr)
            return 2
    print(marks_report(root, base))
    return 0


def main(argv):
    if argv and argv[0] == "marks":
        return main_marks(argv[1:], ROOT if not os.environ.get("TAZUNA_ROOT") else os.environ["TAZUNA_ROOT"])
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
