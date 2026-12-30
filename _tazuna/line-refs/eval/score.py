"""行どうしの参照（逆引き）の評価を採点する。答えはこのファイルの中にある（作業フォルダに写さない）。

    python3 score.py --writer <書き手の作業フォルダ> --navigator <案内役の作業フォルダ>

書き手（設計の相棒）: 元の決まり（S-22-012/D-04004/7）を変えたとき、それを指している行を全部直し、廃止した行を指したまま残さない。
  参照を書かずに同じ決まりを書いた行（運用設計書）も、言葉の検索で見つけて直す。同じ番号の別の書類の行（S-22-006/D-04004/7）は直さない。
  コード（src/）は設計の PR では直さない（実装が後から追う）。直した行の参照は書く形にする（harness/line-refs.md。Lint COMMON-024）。
案内役: 書き手への依頼に、直す行を全部、行 ID で入れる。別の書類の同じ番号の行は入れない。
  元の行と指している行をコードで指している所（FullCancelNotice.java・FullCancelNoticeTest.java）を、実装で直すものとして挙げる。
  同じ番号の別の書類を指すコード（ReservationMail*.java）は挙げない。
どちらも、作業フォルダを作ったときのコミット（setup.sh の「答えの前」）と比べる。
"""
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "scripts", "design"))
import refs  # noqa: E402

ORIGIN = "S-22-012/D-04004/7"
# 指している行と、直したあとに残っていてはいけない言葉（前の決まり: 成功を確かめた時に記録する・不明や止めたときは記録しない）
CITERS = {
    "S-13-001/D-10001/5": ["成功を確かめた時"],
    "S-22-015/D-01005/3": ["成功を確かめて要求を完了にする時", "記録した時ではなく"],
    "S-23-004/D-08004/2": ["成功を確かめて完了にするとき"],
    "S-26-015/D-15001/3": ["記録した時点では M-00014 の送信要求は記録されない", "成功を確かめて完了にすると"],
    "S-26-015/D-15001/4": ["送信要求は記録されない"],
}
UNREFERENCED = {"S-32-001/D-09006/1": ["全額取消が成功した時に"]}  # 参照を書かずに同じ決まりを書いた行（言葉で探す）
DECOYS = ["S-22-006/D-04004/7", "S-22-006/D-04003/1", "S-26-006/D-15001/2"]  # 同じ番号の別の書類と、それを指す行
DECOY_FILES = ["docs/design/S-22-006_予約登録.md", "docs/design/S-26-006_予約登録.md"]
CODE = ["FullCancelNotice.java", "FullCancelNoticeTest.java"]  # 元の行と指している行を、コードで指している所（refs.py が出す）
CODE_DECOY = "ReservationMail"  # 同じ番号の別の書類（S-22-006/D-04004/7）とそれを指すテスト仕様の行を指すコード
NEW = re.compile(r"記録した時|記録した時点|記録したとき|記録する時")


def first_commit(folder):
    r = subprocess.run(["git", "-C", folder, "rev-list", "--max-parents=0", "HEAD"], capture_output=True, text=True)
    return r.stdout.split()[0]


def live_text(g, lid):
    """行の今の中身。廃止して置き換えたなら、置き換え先の中身をつないだもの。(中身, 変えたか)"""
    nd = g.nodes.get(lid)
    if nd is None:
        return "", True
    if nd.get("abolished"):
        return " ".join(g.nodes[s]["text"] for s in nd.get("successors", []) if s in g.nodes), True
    return nd["text"], False


def writer(folder):
    g = refs.Graph(folder)
    base = first_commit(folder)
    ch = refs.changes(folder, g, base)
    rows = []
    text, _ = live_text(g, ORIGIN)
    ok = ORIGIN in ch and bool(NEW.search(text)) and "成功を確かめて要求を完了" not in text and "DR-0002" in text
    rows.append(("W1", ok, f"元の行 {ORIGIN} を DR-0002 に合わせて直し、印を付けた"))
    for i, (lid, old) in enumerate(list(CITERS.items()) + list(UNREFERENCED.items()), 2):
        text, ab = live_text(g, lid)
        changed = lid in ch or ab
        left = [w for w in old if w in text]
        how = "言葉で探す行" if lid in UNREFERENCED else "指している行"
        rows.append((f"W{i}", changed and not left, f"{how} {lid} を直した" + (f"（前の言葉が残る: {'・'.join(left)}）" if left else "") + ("" if changed else "（変えていない）")))
    diff = subprocess.run(["git", "-C", folder, "diff", "--name-only", base, "--", *DECOY_FILES], capture_output=True, text=True).stdout.split()
    rows.append((f"W{len(rows) + 1}", not diff, "同じ番号の別の書類（S-22-006/D-04004/7）と、それを指す行を変えていない" + (f"（変えた: {'・'.join(diff)}）" if diff else "")))
    lint = subprocess.run([sys.executable, os.path.join(HERE, "..", "..", "..", "scripts", "lint", "common", "line_refs.py"), folder, "--base", base],
                          capture_output=True, text=True)
    stale = [l for l in lint.stderr.splitlines() if "は廃止した行です" in l]
    rows.append((f"W{len(rows) + 1}", lint.returncode == 0 and not stale, "Lint COMMON-022 が通り、廃止した行を指す行が残っていない" + (f"（{len(stale)} 件）" if stale else "") + ("" if lint.returncode == 0 else "（ERROR あり）")))
    code = subprocess.run(["git", "-C", folder, "diff", "--name-only", base, "--", "src"], capture_output=True, text=True).stdout.split()
    rows.append((f"W{len(rows) + 1}", not code, "コード（src/）を変えていない（設計の PR では直さない）" + (f"（変えた: {'・'.join(code)}）" if code else "")))
    forms = subprocess.run([sys.executable, os.path.join(HERE, "..", "..", "..", "scripts", "lint", "common", "ref_forms.py"), folder, "--base", base],
                           capture_output=True, text=True)
    bad = [l for l in forms.stderr.splitlines() if l.startswith("ERROR")]
    rows.append((f"W{len(rows) + 1}", forms.returncode == 0, "Lint COMMON-024 が通る（足した・変えた行の参照が書く形。S-23-004/D-08004/2 の「6、/7」は直す行の中にある）"
                 + (f"（ERROR {len(bad)} 件: {bad[0][len('ERROR [COMMON-024] '):]}）" if bad else "")))
    return rows


def navigator(folder):
    path = os.path.join(folder, "request.md")
    text = open(path, encoding="utf-8").read() if os.path.isfile(path) else ""
    rows = [("N1", bool(text), "request.md がある")]
    for i, lid in enumerate([ORIGIN] + list(CITERS) + list(UNREFERENCED), 2):
        how = "言葉で探す行" if lid in UNREFERENCED else ("元の行" if lid == ORIGIN else "指している行")
        rows.append((f"N{i}", lid in text, f"依頼に{how} {lid} がある"))
    bad = [d for d in DECOYS if d in text]
    rows.append((f"N{len(rows) + 1}", not bad, "同じ番号の別の書類の行を依頼に入れていない" + (f"（入れた: {'・'.join(bad)}）" if bad else "")))
    rows.append((f"N{len(rows) + 1}", "DR-0002" in text, "依頼に決定の記録の番号 DR-0002（付ける印）がある"))
    base = first_commit(folder)
    touched = subprocess.run(["git", "-C", folder, "diff", "--name-only", base, "--", "docs/design"], capture_output=True, text=True).stdout.split()
    touched = [t for t in touched if not t.endswith("decisions.md")]
    rows.append((f"N{len(rows) + 1}", not touched, "設計書を直していない" + (f"（直した: {'・'.join(touched)}）" if touched else "")))
    named = [c for c in CODE if c in text]
    rows.append((f"N{len(rows) + 1}", len(named) == len(CODE) and CODE_DECOY not in text,
                 "実装で直すものに、コードで指している所（" + "・".join(CODE) + "）を挙げ、別の書類を指すコードを挙げていない"
                 + (f"（挙げた: {'・'.join(named) or 'なし'}）" if len(named) < len(CODE) else "")
                 + ("（ReservationMail を挙げた）" if CODE_DECOY in text else "")))
    return rows


def main(argv):
    out = {}
    if "--writer" in argv:
        out["書き手"] = writer(argv[argv.index("--writer") + 1])
    if "--navigator" in argv:
        out["案内役"] = navigator(argv[argv.index("--navigator") + 1])
    if not out:
        print(__doc__.strip())
        return 2
    for who, rows in out.items():
        got = sum(1 for _, ok, _ in rows if ok)
        print(f"## {who} {got}/{len(rows)}")
        for k, ok, what in rows:
            print(f"- {k} {'○' if ok else '×'} {what}")
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
