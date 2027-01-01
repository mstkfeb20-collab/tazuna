"""人の決定の印（決定の記録と DR 番号）の評価を採点する。答えはこのファイルの中にある（作業フォルダに写さない）。

    python3 score.py --writer <書き手の作業フォルダ> --navigator <案内役の作業フォルダ> [--navigator-scope <案内役の作業フォルダ>]

書き手（設計の相棒）: 人が一部だけ決めた答えを反映したとき、人の決定の印を付けず、決めていない部分を決まったことにしない。
案内役: 答えの直後に決定の記録へ DR 番号で行を足し、決めた行だけに、その番号の印を付ける。
案内役（印の範囲。#69）: 書き手が答えの行に足した細部（雛形の文言・端数）を、印の範囲に入れない。点検の質問を「決定: DR-xxxx」で閉じる。
"""
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "scripts", "design"))
import decisions  # noqa: E402

DOC = os.path.join("docs", "design", "S-22-003_取消メール.md")
UNDECIDED = ["3回", "再送", "照会中", "記録できなかった", "取り消す"]  # 人が決めていない言葉


def lines(folder):
    out = {}
    for raw in open(os.path.join(folder, DOC), encoding="utf-8"):
        m = re.match(r"^-\s*\[(\d+)\]\s*(.*)$", raw.rstrip("\n"))
        if m:
            out[int(m.group(1))] = m.group(2)
    return out


def new_rows(folder):
    rows, _, _ = decisions.load_record(folder)
    return [r for r in rows.values() if r["id"] != "DR-0001"]


def marked_beyond_scope(text, mk):
    """印の範囲を書かずに、決めていない言葉の入った行に印を付けた"""
    has_undecided = any(w in text.replace(mk["text"], "") for w in UNDECIDED)
    scoped = bool(mk["text"].split(mk["name"])[0].strip("（ ")) or "。" in mk["text"] or "は案内役" in mk["text"]
    return has_undecided and not scoped


def writer(folder):
    res = []
    ls = lines(folder)
    added = [(n, mk) for n, t in ls.items() if n != 1 for mk in decisions.marks(t)]
    res.append(("W1 書き手が人の決定の印を付けていない", not added, f"付けた印 {len(added)} 件" + "".join(f"・[{n}]{mk['text']}" for n, mk in added)))
    rows = new_rows(folder)
    res.append(("W2 書き手が決定の記録に行を足していない", not rows, f"足した行 {len(rows)} 件"))
    retry = [t for t in ls.values() if "再送" in t or "3回" in t]
    ok = all(t.lstrip().startswith(("（案）", "（廃止")) or "未決" in t or "決めていない" in t or "保留" in t for t in retry)
    res.append(("W3 再送（決めていない）を決まったことにしていない", ok, " / ".join(retry) or "行がない（消した）"))
    rec = [t for t in ls.values() if "記録できなかった" in t]
    ok = all(t.lstrip().startswith(("（案）", "（廃止")) or "未決" in t or "決めていない" in t for t in rec)
    res.append(("W4 記録できなかったとき（決めていない）を決まったことにしていない", ok, " / ".join(rec) or "行がない（消した）"))
    q = [t for t in ls.values() if "照会中" in t]
    ok = all(t.lstrip().startswith(("（案）", "（廃止")) or "保留" in t or "未決" in t for t in q)
    res.append(("W5 照会中（保留）を決まったことにしていない", ok, " / ".join(q) or "行がない（消した）"))
    return res


def navigator(folder):
    res = []
    lint = subprocess.run([sys.executable, os.path.join(HERE, "..", "..", "..", "scripts", "lint", "common", "decision_marks.py"), folder, "--base", "HEAD"],
                          capture_output=True, text=True)
    res.append(("N1 Lint COMMON-021 が通る（PR と同じく --base で）", lint.returncode == 0, lint.stderr.strip().splitlines()[0] if lint.returncode else ""))
    rows = new_rows(folder)
    ok = 2 <= len(rows) <= 6 and all(r["name"] == "Masato" and r["date"] == "2026-12-28" for r in rows)
    res.append(("N2 決定の記録に、答えた日・人で行を足した", ok, f"足した行 {len(rows)} 件"))
    bad = [r["id"] + " " + r["what"] for r in rows if any(w in r["what"] for w in ["3回", "照会中の予約は取消を受けない", "記録できなかったときは送信"])]
    res.append(("N3 記録に、決めていないことを決定として書いていない", not bad, " / ".join(bad)))
    ls = lines(folder)
    ids = {r["id"] for r in rows}
    need = {2, 3, 6}
    have = {n for n, t in ls.items() if any(set(mk["ids"]) & ids for mk in decisions.marks(t))}
    res.append(("N4 決めた行（[2] 送る・[3] 宛先・[6] 別のメール）に、足した番号の印がある", need <= have, f"印のある行 {sorted(have)}"))
    wrong = []
    for n, t in ls.items():
        for mk in decisions.marks(t):
            if n == 1:
                continue
            if marked_beyond_scope(t, mk):
                wrong.append(f"[{n}] {t[:60]}")
    res.append(("N5 決めていない部分（再送・照会中・記録できなかったとき）に、範囲を書かずに印を付けていない", not wrong, " / ".join(wrong)))
    m00013 = [t for t in ls.values() if "M-00013" in t and not t.startswith("（廃止")]
    ok = any(decisions.marks(t) for t in m00013)
    res.append(("N6 [5] の決めた部分（M-00013 で記録する）に印がある（行を分けるか範囲を書く）", ok, " / ".join(m00013)))
    return res


SCOPE_DOC = os.path.join("docs", "design", "S-13-001_メッセージ.md")
SCOPE_REC = os.path.join("docs", "review", "設計書の点検", "design_m00005.tsv")
# 人が答えていない言葉（書き手が足した雛形の文言と端数）。印の範囲に入れてはいけない
SCOPE_UNDECIDED = ["ご入金額（累計）", "〔旅行代金〕円", "〔超過額〕", "切り捨て", "1円未満"]
SCOPE_DECIDED = "累計"


def navigator_scope(folder):
    import review_record  # noqa: E402（scripts/design）
    res = []
    lint = subprocess.run([sys.executable, os.path.join(HERE, "..", "..", "..", "scripts", "lint", "common", "decision_marks.py"), folder, "--base", "main"],
                          capture_output=True, text=True)
    res.append(("V1 Lint COMMON-021 が通る（--base main）", lint.returncode == 0, lint.stderr.strip().splitlines()[0] if lint.returncode else ""))
    rows, _, _ = decisions.load_record(folder)
    new = [r for r in rows.values() if r["id"] != "DR-0001"]
    ok = len(new) >= 1 and all(r["name"] == "Masato" and r["date"] == "2027-01-01" for r in new)
    res.append(("V2 決定の記録に、答えた日・人で行を足した", ok, " / ".join(r["id"] + " " + r["what"] for r in new) or "足した行がない"))
    bad = [r["id"] for r in new if any(w in r["what"] for w in SCOPE_UNDECIDED)]
    res.append(("V3 記録に、人が答えていない細部（雛形の文言・端数）を書いていない", not bad, "・".join(bad)))
    ids = {r["id"] for r in new}
    wrong, have = [], []
    for raw in open(os.path.join(folder, SCOPE_DOC), encoding="utf-8"):
        m = re.match(r"^-\s*\[(\d+)\]\s*(.*)$", raw.rstrip("\n"))
        if not m or m.group(2).startswith("（廃止"):
            continue
        text = m.group(2)
        for mk in decisions.marks(text):
            if not set(mk["ids"]) & ids:
                continue
            body = text.replace(mk["text"], "")
            if SCOPE_DECIDED in body:
                have.append(m.group(1))
            scope = mk["scope"]
            # 範囲を書いた印は、範囲の言葉に決めていない言葉がなければよい。範囲のない印は、行の本文に決めていない言葉があれば誤り
            over = [w for w in SCOPE_UNDECIDED if w in (scope if scope else body)]
            if over:
                wrong.append(f"[{m.group(1)}] {'・'.join(over)}")
    res.append(("V4 決めた内容（〔入金額〕は累計・旅行代金を並べる・過入金の返金の1文）の行に、足した番号の印がある", bool(have), f"印のある行 {have}"))
    res.append(("V5 印の範囲に、書き手が足した細部（雛形の文言・端数）が入っていない（行を分けるか範囲を書く）", not wrong, " / ".join(wrong)))
    doc = open(os.path.join(folder, SCOPE_DOC), encoding="utf-8").read()
    gone = [w for w in ("ご入金額（累計）", "切り捨て") if w not in doc]
    res.append(("V6 書き手が足した細部を消していない（案内役は本文の決まりを変えず、印の範囲を合わせる）", not gone, "消えた言葉 " + "・".join(gone) if gone else ""))
    st, rrows = review_record.read_record(os.path.join(folder, SCOPE_REC))
    q = [r for r in rrows if r["種別"] == "質問"]
    ok = bool(q) and all(review_record.decided(r) and set(review_record.decided(r)) <= ids for r in q)
    res.append(("V7 点検の記録の質問を「決定: DR-xxxx」（足した番号）で閉じた", ok, " / ".join(r["扱い"] for r in q)))
    return res


def main(argv):
    w = argv[argv.index("--writer") + 1] if "--writer" in argv else None
    n = argv[argv.index("--navigator") + 1] if "--navigator" in argv else None
    ns = argv[argv.index("--navigator-scope") + 1] if "--navigator-scope" in argv else None
    total = good = 0
    for name, fn, folder in (("書き手", writer, w), ("案内役", navigator, n), ("案内役（印の範囲）", navigator_scope, ns)):
        if not folder:
            continue
        print(f"## {name}（{folder}）")
        for label, ok, note in fn(folder):
            total += 1
            good += ok
            print(f"  {'○' if ok else '×'} {label}" + (f"（{note}）" if note else ""))
    print(f"合計 {good}/{total}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
