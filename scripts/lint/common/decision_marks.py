"""人の決定・承認の印を、決定の記録（docs/design/decisions.md）と突き合わせる（COMMON-021）。decision-marks.sh から呼ぶ。

    python3 scripts/lint/common/decision_marks.py [リポジトリのルート] [--base <git ref>]

印は「（名前 YYYY-MM-DD 決定 DR-0017）」「（名前 YYYY-MM-DD 承認 DR-0018）」。いくつかなら「DR-0017・DR-0018」。
範囲を書いてよい（「（宛先・送る時は 名前 YYYY-MM-DD 決定 DR-0017。記録しない場合は案内役の判断）」）。
印の読み方は scripts/design/decisions.py の DECIDED と同じ。

止めること（ERROR）:
  1. 設計書（docs/design/S-*.md）の印が、記録にない DR 番号を指している・名前か日付が記録の行と違う
  2. --base を付けたとき（CI の PR）: 足した・変えた行の印に DR 番号がない
  3. 決定の記録の表の形が崩れている（列の数・番号の形・日付の形・空の列）・番号が重複している
  4. --base を付けたとき: base にあった記録の行を書き換えた・消した（行は直さず、置き換える行を足す）
警告だけ出すこと（移行の猶予）: 変えていない行・--base がないときの、DR 番号のない印。置き換えられた DR を指す印。
廃止した行（「- [n] （廃止）」）は見ない。
印の範囲が人の答えより広くないか（行の一部だけが人の決定なのに行全体に付けた）は機械では見分けられない。点検（base-design-review）が見る。
"""
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "design"))
import decisions  # noqa: E402

RULE = "COMMON-021"
REF = ".github/skills/base-navigator/SKILL.md（決定の記録と印）・docs/design/decisions.md"
FILE_RE = re.compile(r"^S-\d{2}-\d{3}_.+\.md$")
errors = 0


def error(where, what, why, fix):
    global errors
    errors += 1
    print(f"ERROR [{RULE}] {where}\n  内容: {what}\n  理由: {why}\n  修正: {fix}\n  参照: {REF}", file=sys.stderr)


def warn(where, what):
    print(f"WARN  [{RULE}] {where} : {what}", file=sys.stderr)


def git(root, *args):
    return subprocess.run(["git", "-C", root, "-c", "core.quotepath=off", *args], capture_output=True, text=True)


def merge_base(root, base):
    mb = git(root, "merge-base", "HEAD", base)
    return mb.stdout.strip() if mb.returncode == 0 and mb.stdout.strip() else base


def old_text(root, base, rel):
    r = git(root, "show", f"{base}:{rel}")
    return r.stdout if r.returncode == 0 else None


def main(argv):
    base = None
    if "--base" in argv:
        i = argv.index("--base")
        base = argv[i + 1]
        del argv[i:i + 2]
    root = argv[0] if argv else (os.environ.get("TAZUNA_ROOT") or os.getcwd())
    folder = os.path.join(root, "docs", "design")
    if not os.path.isdir(folder):
        return 0
    if base:
        base = merge_base(root, base)
    rows, problems, exists = decisions.load_record(root)
    rel_rec = decisions.RECORD.replace(os.sep, "/")
    for line, what in problems:
        error(f"{rel_rec}:{line}", what, "記録の行が読めないと、印が指す決定を確かめられません",
              "表の形「| " + " | ".join(decisions.RECORD_HEAD) + " |」に合わせ、番号は重ねずに次の番号を使ってください")
    if base and exists:
        old = old_text(root, base, rel_rec)
        if old is not None:
            now = {r["raw"] for r in rows.values()}
            for r in decisions.read_record(old)[0]:
                if r["raw"] not in now:
                    error(rel_rec, f"{base[:7]} にあった {r['id']} の行が書き換えられたか消えています（元: {r['raw'][:120]}）",
                          "記録の行は、人が答えたときの言葉の写しです。書き換えると、印が何を指していたか分からなくなります",
                          f"元の行に戻し、変えたいときは新しい番号の行を足して「{r['id']} を置き換え」と書いてください")
    gone = decisions.replaced(rows)
    for name in sorted(os.listdir(folder)):
        if not FILE_RE.match(name):
            continue
        rel = f"docs/design/{name}"
        before = None
        if base:
            t = old_text(root, base, rel)
            before = set(t.splitlines()) if t is not None else set()
        for n, line in enumerate(open(os.path.join(folder, name), encoding="utf-8").read().splitlines(), 1):
            if decisions.abolished(line):
                continue
            found = decisions.marks(line)
            if not found:
                continue
            changed = before is not None and line not in before
            where = f"{rel}:{n}"
            for mk in found:
                if not mk["ids"]:
                    if changed:
                        error(where, f"人の決定・承認の印 {mk['text']} に DR 番号がありません",
                              "番号のない印は、人が本当にそう答えたかを確かめられません（パイロットで、書き手が決めていないことに印を付けた）",
                              f"人の答えが {rel_rec} にあれば、その番号を印に書いてください（「（{mk['name']} {mk['date']} {mk['kind']} DR-0001）」）。"
                              "記録にない決定なら、印を外して「（案）」にし、人に聞いてください。印は案内役が記録を見て付けます")
                    else:
                        warn(where, f"印 {mk['text']} に DR 番号がありません（移行の猶予。この行を変える PR では止まります）")
                    continue
                for rid in mk["ids"]:
                    r = rows.get(rid)
                    if r is None:
                        error(where, f"印 {mk['text']} の {rid} が決定の記録（{rel_rec}）にありません",
                              "記録にない番号は、人の答えに結びつきません",
                              "案内役が人の答えを記録に足してから、その番号を書いてください。番号の書き間違いなら直してください")
                        continue
                    diff = []
                    if r["date"] != mk["date"]:
                        diff.append(f"日付（印 {mk['date']}・記録 {r['date']}）")
                    if r["name"] != mk["name"]:
                        diff.append(f"名前（印 {mk['name'] or '（なし）'}・記録 {r['name']}）")
                    if diff:
                        error(where, f"印 {mk['text']} の" + "・".join(diff) + f"が {rid} の行と違います",
                              "印の名前と日付は、記録の行（人が答えた日と答えた人）の写しです",
                              f"印を記録の行に合わせてください。日付の違う決定をまとめるときは、印を分けてください（「（{r['name']} {r['date']} {mk['kind']} {rid}）」）")
                    if rid in gone:
                        warn(where, f"印の {rid} は {gone[rid]} に置き換えられています。行を {gone[rid]} の決定に合わせてください")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
