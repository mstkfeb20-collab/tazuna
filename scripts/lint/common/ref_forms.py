"""参照のように見えて、行の参照の書く形になっていないものを見つける（COMMON-024）。ref-forms.sh から呼ぶ。

    python3 scripts/lint/common/ref_forms.py [リポジトリのルート] [--base <git ref>]

決まりは harness/line-refs.md、見分け方は scripts/design/code_refs.py の check（refs.py・COMMON-022・023 と同じ部品）。
見る所（refs.py が参照を読む所と同じ）:
  設計書（docs/design/S-*.md）の全部の行・決定の記録（docs/design/decisions.md）・上流の変更の提案（docs/proposals/*.md）・
  モック（docs/design/mock/*.html）のコメント・テストの @Tag の値・本体コードと DDL のコメント（読む所は code_refs.py）
出すもの: 全角の「／」・参照の中の空白・桁の違う番号（S-2-15・D-1005・DR-017）・書類の種類だけの「S-20/…」・
  続けの区切りが「・」でない（「、/9」「,/9」）・「/」のない続け（「・8」）・「〜」でない範囲（「/5~/7」「/5-7」）・
  コードの書類の番号のない参照（D-xxxxx/n）・続けや範囲を書いた @Tag。
止める（ERROR）: --base を付けたとき（CI の PR）、その行を PR で足した・変えたなら止める。
警告（WARN）: 変えていない行と、--base がないとき（移行の猶予。この行を変える PR では止まる）。
決まりの形の参照が、ない行・廃止した行を指しているかは見ない（COMMON-022・023）。
"""
import os
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "design"))
import catalog  # noqa: E402
import code_refs  # noqa: E402

RULE = "COMMON-024"
REF = code_refs.GRAMMAR_DOC + "（行の参照の書き方）"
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


def old_lines(root, base, rel):
    """base にあったファイルの行の集合（なかったファイルは空）。base がなければ None"""
    if not base:
        return None
    r = git(root, "show", f"{base}:{rel}")
    return set(r.stdout.splitlines()) if r.returncode == 0 else set()


def regions(root):
    """[(リポジトリからのパス, 本文, [(はじめ, 終わり, 場所の種類)])]。場所の種類は code_refs.check の where"""
    design = os.path.join(root, "docs", "design")
    out = []
    names = [f"docs/design/{n}" for n in catalog.design_files(design).values()]
    names += ["docs/design/decisions.md"] if os.path.isfile(os.path.join(design, "decisions.md")) else []
    prop = os.path.join(root, "docs", "proposals")
    names += [f"docs/proposals/{n}" for n in sorted(os.listdir(prop)) if n.endswith(".md")] if os.path.isdir(prop) else []
    for rel in names:
        text = code_refs.read(os.path.join(root, rel)) or ""
        out.append((rel, text, [(0, len(text), "design")]))
    mock = os.path.join(design, "mock")
    for n in sorted(os.listdir(mock)) if os.path.isdir(mock) else []:
        if n.endswith(".html"):
            text = code_refs.read(os.path.join(mock, n)) or ""
            out.append((f"docs/design/mock/{n}", text, [(s, e, "design") for s, e in code_refs._markup(text)]))
    for rel, side in code_refs.files(root).items():
        text = code_refs.read(os.path.join(root, rel))
        if not text or ("S-" not in text and "D-" not in text):
            continue
        if side == "test":
            spans = [(m.start(1), m.end(1), "tag") for m in code_refs.TAG_RE.finditer(text)]
        else:
            spans = [(s, e, "comment") for s, e in code_refs.comments(text, rel)]
        out.append((rel, text, spans))
    return out


def main(argv):
    base = None
    if "--base" in argv:
        i = argv.index("--base")
        base = argv[i + 1]
        del argv[i:i + 2]
    root = argv[0] if argv else (os.environ.get("TAZUNA_ROOT") or os.getcwd())
    if not os.path.isdir(os.path.join(root, "docs", "design")):
        return 0
    if base:
        base = merge_base(root, base)
    types = {}
    for inst in catalog.design_files(os.path.join(root, "docs", "design")):
        types.setdefault(inst[:4], []).append(inst)
    for rel, text, spans in regions(root):
        before = None
        lines = text.splitlines()
        for s, e, where in spans:
            for o in code_refs.check(text[s:e], where, types):
                n = text.count("\n", 0, s + o["start"]) + 1
                if before is None:
                    before = old_lines(root, base, rel)
                changed = before is not None and n <= len(lines) and lines[n - 1] not in before
                shown = o["text"].replace("\n", " ")
                if where == "tag":
                    shown = f'@Tag("{shown}")'
                what = f"「{shown}」は行の参照の書く形になっていません（{o['why']}）"
                fix = (f"「{o['fix']}」と書いてください" if o["fix"] else
                       f"{code_refs.GRAMMAR_DOC} の「書く形」に直してください（どの行を指すかは書いた人が確かめる）")
                if changed:
                    error(f"{rel}:{n}", what,
                          "書く形でない参照は、逆引き（refs.py）と Lint（COMMON-022・023）が読まないか、書いた人と違う読み方をします。"
                          "読めない参照は黙って抜け、決まりを変えたときに直し漏れます", fix)
                else:
                    warn(f"{rel}:{n}", f"{what}（移行の猶予。この行を変える PR では止まります）。{fix}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
