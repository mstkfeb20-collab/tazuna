"""COMMON-019: 業務の値と状態を、コード・画面の雛形・メッセージに直書きしない。

決まりの正本は docs/conventions.md の「値の持ち方」。
- 業務の値（業務が変えうる、業務承認が要る値）は、設計書の「変わりうるパラメータの持ち方」（D-04010）に
  1行1つ「- [n] 名前: 値単位（設定: キー）」で書き、設定ファイルから読む
  - 設定のキーが設定ファイル（src/main/resources/application*.yml・*.properties）にない → ERROR
  - 値が単位と一緒に（21日前・20%・12歳・9人 など）コード・雛形・メッセージに書かれている → ERROR
  - 人数・件数の値が、画面の雛形の min/max 属性に書かれている → ERROR
  - D-04010 の行が上の形になっていない → WARN（Lint が読めない）
- 状態の値（DDL の CHECK (列 IN ('A', 'B')) の値）は domain の状態の定義だけが持つ
  - domain の外の Java に文字列 "A" で書かれている → ERROR（SQL ではパラメータとして渡す）
- 技術の値（タイムアウト・件数など）は一覧にしない。domain・application の数字の直書き（マジックナンバー）は WARN

今あるずれを直すまでのあいだは harness/hardcode-allow.txt に「パス<TAB>見つかった文字<TAB>#issue」で書けば（--baseline "#issue" で一覧を出せる）
WARN にとどまる（人が書く。issue の番号がない行は効かない）。直してもう見つからない行が残っていたら ERROR（消させる）。
案内役が件数と、issue が閉じたのに残る行を出す。単体工程を終える前に、一覧を空にするか、残す行に4列目「受け入れる: 理由」を書く。行に「tazuna:allow-literal 理由」を書けば、その行は見ない。
"""
import os
import re
import sys

RULE = "COMMON-019"
REF = "docs/conventions.md の「値の持ち方」"
UNITS = ("日前", "日後", "営業日", "日", "か月", "年", "歳", "人", "件", "%", "円", "時間", "分")
PARAM = re.compile(r"^-\s*\[\d+\]\s*(?!（廃止）)(.+?)[:：]\s*([0-9]+(?:\.[0-9]+)?)\s*(" + "|".join(map(re.escape, UNITS)) + r")?.*?（設定[:：]\s*([A-Za-z0-9_.\-]+)\s*）")
LINE = re.compile(r"^-\s*\[\d+\]\s*(.*)$")
HEAD = re.compile(r"^##\s+(D-\d{5})\b")
CHECK_IN = re.compile(r"CHECK\s*\(\s*([a-z_][a-z0-9_]*)\s+IN\s*\(([^)]*)\)", re.I)
QUOTED = re.compile(r"'([A-Z][A-Z0-9_]{2,})'")
ALLOW_LINE = "tazuna:allow-literal"
CODE_DIRS = ("src/main/java", "src/main/resources/templates", "src/main/resources/static")
MSG_FILE = re.compile(r"messages.*\.properties$")
MAGIC = re.compile(r"(?<![\w.$\"'])(\d{2,}|[3-9])(?![\w.\"'])")
SAFE_NUMBERS = {"10", "100", "1000", "60", "24", "1024"}


def design_params(root):
    """[(場所, 名前, 値, 単位, キー)] と 形になっていない行 [(場所, 本文)]"""
    folder = os.path.join(root, "docs", "design")
    params, loose = [], []
    if not os.path.isdir(folder):
        return params, loose
    for name in sorted(os.listdir(folder)):
        if not (name.startswith("S-") and name.endswith(".md")):
            continue
        inst = name.split("_")[0]
        head = None
        for raw in open(os.path.join(folder, name), encoding="utf-8"):
            line = raw.rstrip("\n")
            h = HEAD.match(line)
            if h:
                head = h.group(1)
                continue
            if line.startswith("## "):
                head = None
                continue
            if head != "D-04010":
                continue
            m = LINE.match(line)
            if not m or m.group(1).startswith("（廃止）"):
                continue
            num = re.match(r"^-\s*\[(\d+)\]", line).group(1)
            where = f"{inst}/D-04010/{num}"
            p = PARAM.match(line)
            if p:
                params.append((where, p.group(1).strip(), p.group(2), p.group(3) or "", p.group(4)))
            else:
                loose.append((where, m.group(1)[:60]))
    return params, loose


def config_keys(root):
    keys = set()
    res = os.path.join(root, "src", "main", "resources")
    if not os.path.isdir(res):
        return None
    for name in os.listdir(res):
        path = os.path.join(res, name)
        if re.match(r"application.*\.(yml|yaml)$", name):
            stack = []
            for raw in open(path, encoding="utf-8"):
                if not raw.strip() or raw.lstrip().startswith("#") or raw.lstrip().startswith("-"):
                    continue
                m = re.match(r"^(\s*)([A-Za-z0-9_.\-]+)\s*:", raw)
                if not m:
                    continue
                depth = len(m.group(1))
                while stack and stack[-1][0] >= depth:
                    stack.pop()
                stack.append((depth, m.group(2)))
                keys.add(".".join(k for _, k in stack))
        elif re.match(r"application.*\.properties$", name):
            for raw in open(path, encoding="utf-8"):
                m = re.match(r"^\s*([A-Za-z0-9_.\-]+)\s*[=:]", raw)
                if m:
                    keys.add(m.group(1))
    return keys


def code_files(root):
    out = []
    for d in CODE_DIRS:
        base = os.path.join(root, d)
        for dp, _, fs in os.walk(base):
            for f in fs:
                if f.endswith((".java", ".html", ".js", ".txt", ".ftl", ".mustache")):
                    out.append(os.path.relpath(os.path.join(dp, f), root))
    res = os.path.join(root, "src", "main", "resources")
    if os.path.isdir(res):
        for f in os.listdir(res):
            if MSG_FILE.search(f):
                out.append(os.path.relpath(os.path.join(res, f), root))
    return sorted(out)


def statuses(root):
    found = set()
    folder = os.path.join(root, "db", "schema")
    if not os.path.isdir(folder):
        return found
    for name in os.listdir(folder):
        if name.endswith(".sql"):
            text = open(os.path.join(folder, name), encoding="utf-8").read()
            for m in CHECK_IN.finditer(text):
                found.update(QUOTED.findall(m.group(2)))
    return found


def allow_entries(root):
    """許可の一覧の行。[(行番号, パス, 文字, issue の番号 or None, 受け入れた理由 or None)]（案内役も使う）"""
    path = os.path.join(root, "harness", "hardcode-allow.txt")
    out = []
    if not os.path.isfile(path):
        return out
    for i, raw in enumerate(open(path, encoding="utf-8"), 1):
        if raw.startswith("#") or raw.count("\t") < 2:
            continue
        cols = raw.rstrip("\n").split("\t")
        m = re.search(r"#(\d+)", cols[2])
        acc = next((c.split(":", 1)[1].strip() if ":" in c else c.split("：", 1)[1].strip()
                    for c in cols[3:] if c.strip().startswith("受け入れる")), None)
        out.append((i, cols[0].strip(), cols[1].strip(), int(m.group(1)) if m else None, acc))
    return out


def allow_list(root):
    return {(p, lit): f"#{n}" for _, p, lit, n, _ in allow_entries(root) if n}


def is_domain(path):
    return "/domain/" in path.replace(os.sep, "/")


def main(root, baseline_issue=None):
    errors = 0
    found = []
    params, loose = design_params(root)
    allows = allow_list(root)

    def report(path, lineno, lit, what, why, fix):
        nonlocal errors
        found.append((path, lit))
        issue = allows.get((path, lit))
        if issue:
            print(f"WARN  [{RULE}] {path}:{lineno} : {what}（harness/hardcode-allow.txt で {issue} まで許している）", file=sys.stderr)
            return
        errors += 1
        print(f"ERROR [{RULE}] {path}:{lineno}\n  内容: {what}\n  理由: {why}\n  修正: {fix}\n  参照: {REF}", file=sys.stderr)

    for where, text in loose:
        print(f"WARN  [{RULE}] {where} : 業務の値の行が「名前: 値単位（設定: キー）」の形でないので、直書きの検査に使えない（{text}）", file=sys.stderr)

    keys = config_keys(root)
    if keys is not None:
        for where, name, value, unit, key in params:
            if key not in keys:
                errors += 1
                print(f"ERROR [{RULE}] {where}\n  内容: 業務の値「{name}」の設定のキー {key} が設定ファイル（src/main/resources/application*）にない\n"
                      f"  理由: 業務の値は設定から読む決まりなので、キーがないとコードに直書きされる\n"
                      f"  修正: application.yml に {key}: {value} を足し、コードはそこから読む（設計の行のキーが違うなら、設計の行を直す）\n  参照: {REF}", file=sys.stderr)

    texts = {}
    for path in code_files(root):
        try:
            texts[path] = open(os.path.join(root, path), encoding="utf-8").read().splitlines()
        except (UnicodeDecodeError, OSError):
            continue

    for where, name, value, unit, key in params:
        if not unit:
            continue
        lit = f"{value}{unit}"
        pat = re.compile(r"(?<![0-9.])" + re.escape(value) + r"\s*" + re.escape(unit))
        attr = re.compile(r"\b(?:max|min|maxlength)\s*=\s*\"" + re.escape(value) + r"\"") if unit in ("人", "件") else None
        for path, lines in texts.items():
            for i, line in enumerate(lines, 1):
                if ALLOW_LINE in line:
                    continue
                if pat.search(line):
                    report(path, i, lit, f"業務の値「{name}」（{where}）が「{lit}」と直書きされている",
                           "設定の値を変えても、ここだけ古い値のまま残る（変更のシナリオで閉じ込める場所の外）",
                           f"設定 {key} から読んだ値を差し込む（メッセージは引数で、画面の雛形はモデルの値で）")
                elif attr and path.endswith(".html") and attr.search(line):
                    report(path, i, f'max="{value}"', f"業務の値「{name}」（{where}）が画面の雛形の属性に {value} と直書きされている",
                           "設定の値を変えても、画面の入力の上限だけ古い値のまま残る",
                           f"設定 {key} の値をモデルで渡し、th:attr などで差し込む")

    for st in sorted(statuses(root)):
        lit = f'"{st}"'
        for path, lines in texts.items():
            if not path.endswith(".java") or is_domain(path):
                continue
            for i, line in enumerate(lines, 1):
                if ALLOW_LINE in line:
                    continue
                if lit in line or re.search(r"'" + st + r"'", line):
                    report(path, i, st, f"状態の値 {st}（DDL の CHECK）が domain の外に直書きされている",
                           "状態を足したり名前を変えたりするとき、domain の状態の定義のほかにここも直すことになる",
                           "domain の状態の定義（enum など）を通して判定する。SQL では状態をパラメータとして渡す")

    for path, lines in texts.items():
        p = path.replace(os.sep, "/")
        if not p.endswith(".java") or not ("/domain/" in p or "/application/" in p):
            continue
        hits = []
        for i, line in enumerate(lines, 1):
            s = line.strip()
            if (ALLOW_LINE in line or s.startswith(("//", "*", "/*", "@", "import ", "package "))
                    or "static final" in line or "serialVersionUID" in line):
                continue
            code = re.sub(r'"(?:\\.|[^"\\])*"', '""', s)
            for m in MAGIC.finditer(code):
                if m.group(1) not in SAFE_NUMBERS:
                    hits.append(str(i))
                    break
        if hits:
            shown = ",".join(hits[:8]) + ("…" if len(hits) > 8 else "")
            print(f"WARN  [{RULE}] {path} : 数字の直書き（マジックナンバー）が {len(hits)} 行（{shown}）。業務の値なら設定、技術の値なら名前付きの定数か設定にする", file=sys.stderr)
    seen = set(found)
    for i, p, lit, n, _ in allow_entries(root):
        if n and (p, lit) not in seen:
            errors += 1
            print(f"ERROR [{RULE}] harness/hardcode-allow.txt:{i}\n  内容: {p} の「{lit}」はもう見つからないのに、許可の行が残っている（#{n}）\n"
                  f"  理由: 直した後も許可が残ると、同じ場所にまた直書きしても止まらない\n"
                  f"  修正: この行を消す（直した PR の中で消す。許可の一覧は保護されているが、行を消すだけの編集はエージェントにもできる）\n  参照: {REF}", file=sys.stderr)

    if baseline_issue:
        for path, lit in sorted(set(found)):
            if (path, lit) not in allows:
                print(f"{path}\t{lit}\t{baseline_issue}")
        return 0
    return 1 if errors else 0


if __name__ == "__main__":
    # 今あるずれの一覧を出す（取り込みのときに人が確かめて harness/hardcode-allow.txt に足す）:
    #   python3 scripts/lint/common/hardcode.py . --baseline "#150" >> harness/hardcode-allow.txt
    args = sys.argv[1:]
    issue = None
    if "--baseline" in args:
        i = args.index("--baseline"); issue = args[i + 1]; del args[i:i + 2]
    sys.exit(main(args[0] if args else ".", issue))
