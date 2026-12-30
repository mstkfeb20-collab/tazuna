"""設計書の点検（整合: スキル base-design-review、技術: スキル base-tech-review）の結果を記録し、
レビューを始めてよいかを確かめる（COMMON-011）。

    python3 scripts/design/review_record.py begin               # 整合の点検を始めるときに実行する。点検する設計書の指紋を控える
    python3 scripts/design/review_record.py stamp               # 整合の点検の結果を書いた後に実行する。今の設計書の指紋を記録に付ける
    python3 scripts/design/review_record.py begin --kind 技術   # 技術の点検を始めるとき
    python3 scripts/design/review_record.py stamp --kind 技術   # 技術の点検の結果を書いた後に実行する
    python3 scripts/design/review_record.py check               # Lint から呼ぶ（両方の記録を確かめる）
    python3 scripts/design/review_record.py scope --base origin/main   # 差分の点検の材料: 変えた行と、それを参照している場所
    python3 scripts/design/review_record.py stamp --diff origin/main   # 差分の点検の結果を書いた後（記録に点検した範囲を残す）
    python3 scripts/design/review_record.py stamp --confirmed-by 名前 [--range A..B]   # 点検役の代わりに人が差分を読んで確かめた後

差分の点検: 設計工程の出口の後に設計書を直した PR では、全体を点検し直さず、変えた行を起点に点検する
（観点はスキルの「差分の点検」。影響範囲・水平展開・揃い）。指紋の仕組みは同じ（stamp が今の設計書の指紋を付ける）。

点検はレビューではない。書き手が人のレビューの前に使う道具で、件数は品質の指標にしない。
ここで確かめるのは「人のレビューを始めてよいか」（レビュー開始条件）だけ:
  - 記録（整合: docs/review/設計書の点検.tsv、技術: docs/review/技術の点検.tsv）が今の設計書に対するものである（指紋が一致する）
  - 止める種別（整合: 食い違い・未定義・場合分けの抜け・書式の解釈・業務の混入、技術: 欠陥・容量の不足・未記載）の行は、
    直して点検し直すか、「扱い」に次のどちらかがある（「残す: 理由」は「受け入れる」として読む。以前の書き方）
      受け入れる: 理由（決めた人・日付）            … やらないと決めて閉じる
      後で決める: #issue（関門）                   … 本当に後回し。関門は 設計工程の出口・実装の前・結合試験の前 のどれか
      実装へ: 行ID（テストの観点を書いた S-26 の行）  … 仕組みの細部の話なので実装で決め、テストで確かめる。保証とテストの観点は設計書にある
                                                     （場面は転記が行ID の転記先に「点検から（実装で確かめる）」として添える）
      書き戻した: 行ID                               … 「実装へ」の場面をテスト仕様の行（行ID）に書き戻した。転記で添えるのをやめる
      直した: コミット（確かめ: 名前 YYYY-MM-DD）      … 設計書を直した。差分の点検の点検役か人が、直ったと確かめた。（確かめ: …）は人が確かめたとき
                                                     check は、根拠の行ID の行（または同じ見出しに足した行）が、そのコミットで
                                                     （前に記録を変えたコミットからそのコミットまでに）変わったかを機械で確かめ、変わっていなければ止める
    「後で決める」は、関門までに issue を閉じる。設計工程の出口の関門は案内役が出口の判定で数える
  - 質問の行は、「扱い」に「issue: #番号」がある（業務の決定は issue で追う）
  - 業務承認が要の見出しに「（案）」の行が残っていない（AI が仮に置いた業務の判断を、人が確かめて「（案）」を外してある）
    ただし、PR の本文に「設計の段階: 土台」の行がある PR（複数人で分担する前に、全体のドラフトを土台として入れる PR）では、
    （案）は警告にする（（案）は転記されても未決になり、実装されない）。点検の記録の確認はそのまま

記録の形（TSV。# の行は stamp が書く）:
  # 点検した設計書の指紋: <指紋>
  # 差分の点検: <比べる元>..HEAD（変えた行 …）                      … stamp --diff のとき
  # 人が確かめた差分: <A>..<B>（確かめ: 名前 YYYY-MM-DD。変えた行 …）  … stamp --confirmed-by のとき
  種別	根拠の行ID	指摘	扱い

人が確かめた差分（stamp --confirmed-by）: 点検し直し（1回まで）の後に残った止める種別を直し、点検役の代わりに人が差分を読んで
確かめたときに使う。A は前の点検の記録と同じ設計書のコミット（省くと探す）、B は今と同じ設計書のコミット（省くと HEAD）。
A..B の外で設計書が変わっていれば記録を付けない。付けた後に設計書が変われば、ほかの stamp と同じく check が止める。

begin と stamp: 点検を始めるときに begin で設計書の指紋を控え、stamp はそれと今の設計書を比べる。違えば、
古い設計書を点検したか、点検の途中で設計書が変わったので、記録を付けずに止める（点検し直す）。

止めるのは PR で設計書（docs/design/S-*.md）を変えたときだけ。ドラフトの PR と手元では警告にする（書いている途中は止めない）。
"""
import argparse
import datetime
import hashlib
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import catalog  # noqa: E402

RECORD = "docs/review/設計書の点検.tsv"
HEAD = "# 点検した設計書の指紋: "
BEGIN = "# 点検を始めた設計書の指紋: "
DIFF = "# 差分の点検: "
CONFIRMED = "# 人が確かめた差分: "
CONFIRMED_RE = re.compile(r"^# 人が確かめた差分: ([0-9a-f]{7,40})\.\.([0-9a-f]{7,40})（確かめ[:：]\s*(\S+)\s+(\d{4}-\d{2}-\d{2})")
FIXED_RE = re.compile(r"^直した[:：]\s*([0-9a-f]{7,40})(?![0-9a-z])(.*)$")
WHO_RE = re.compile(r"（確かめ[:：]\s*\S+\s+\d{4}-\d{2}-\d{2}）")
OLD_FIXED_RE = re.compile(r"^(受け入れる|残す)[:：]\s*[0-9a-f]{7,40}\s*で直")  # 以前の書き方（直したのに「受け入れる」と書いた）
OLD_CONFIRMED = "# 人の確かめ"  # 以前の書き方（人が確かめた差分を、自由なコメントで残した）
GATES = ("設計工程の出口", "実装の前", "結合試験の前")
DEFER_RE = re.compile(r"^後で決める[:：].*?#(\d+).*?(" + "|".join(GATES) + ")")
IMPL_RE = re.compile(r"^実装へ[:：].*?S-26-\d{3}/D-\d{5}/\d+")
COLUMNS = ["種別", "根拠の行ID", "指摘", "扱い"]
BLOCKING = ("食い違い", "未定義", "場合分けの抜け", "書式の解釈", "業務の混入")
REF = ".github/skills/base-design-review/SKILL.md"

# 点検の種類。整合（書類どうしの噛み合い）と技術（処理・データ・方式が業務の決定を満たし、本番で動き続けるか）
KINDS = {
    "整合": {"record": RECORD, "blocking": BLOCKING, "skill": "base-design-review", "agent": "design-check",
             "name": "設計書の点検", "ref": REF},
    "技術": {"record": "docs/review/技術の点検.tsv", "blocking": ("欠陥", "容量の不足", "未記載"),
             "skill": "base-tech-review", "agent": "tech-check", "name": "技術の点検",
             "ref": ".github/skills/base-tech-review/SKILL.md"},
}


def _hash(files, legacy=False):
    """{書類実体ID: (ファイル名, 中身)} の指紋"""
    h = hashlib.sha1()
    for inst, (name, data) in sorted(files.items()):
        h.update(name.encode())
        h.update(data if legacy else data.replace("（案）".encode("utf-8"), b""))
    return h.hexdigest()[:12]


def fingerprint(design, legacy=False):
    """設計書（S-*.md）の中身の指紋。ID設計.md・Excel は含めない（機能一覧を直しただけで点検し直しにならないように）。
    「（案）」の印は含めない（人が（案）を確かめて印を外しただけで、点検し直しにならないように。中身を変えたら変わる）"""
    files = {}
    for inst, name in catalog.design_files(design).items():
        with open(os.path.join(design, name), "rb") as fp:
            files[inst] = (name, fp.read())
    return _hash(files, legacy)


def _git(root, *args):
    """git の出力。失敗したら None"""
    try:
        r = subprocess.run(["git", "-C", root, "-c", "core.quotepath=off", *args], capture_output=True, text=True)
    except FileNotFoundError:
        return None
    return r.stdout if r.returncode == 0 else None


def _commit(root, rev):
    """rev のコミットの完全な名前。なければ None"""
    out = _git(root, "rev-parse", "--verify", "-q", f"{rev}^{{commit}}")
    return out.strip() if out else None


def design_at(root, design, rev):
    """rev のときの設計書。{書類実体ID: (ファイル名, 中身)}。読めなければ None"""
    rel = os.path.relpath(design, root).replace(os.sep, "/")
    out = _git(root, "ls-tree", "--name-only", rev, rel + "/")
    if out is None:
        return None
    files = {}
    for p in out.splitlines():
        m = catalog.FILE_RE.match(os.path.basename(p))
        if m:
            r = subprocess.run(["git", "-C", root, "show", f"{rev}:{p}"], capture_output=True)
            files[f"{m.group(1)}-{m.group(3)}"] = (os.path.basename(p), r.stdout)
    return files


def same_design(recorded, design):
    """記録の指紋が今の設計書と同じか。v0.36.0 より前の記録（（案）の印を含めて取った指紋）も同じとみなす"""
    return recorded in (fingerprint(design), fingerprint(design, legacy=True))


def read_record(path):
    """(指紋 or None, [行の辞書])"""
    if not os.path.exists(path):
        return None, []
    with open(path, encoding="utf-8") as fp:
        return parse(fp.read())


def parse(text):
    """記録の中身から (指紋 or None, [行の辞書])"""
    fp_, rows = None, []
    for raw in text.splitlines():
        if raw.startswith(HEAD):
            fp_ = raw[len(HEAD):].strip()
            continue
        if raw.startswith(BEGIN):
            continue
        if not raw.strip() or raw.startswith("#"):
            continue
        cols = raw.split("\t")
        if cols[0] == COLUMNS[0]:
            continue
        cols += [""] * (len(COLUMNS) - len(cols))
        rows.append(dict(zip(COLUMNS, [c.strip() for c in cols])))
    return fp_, rows


def pending_proposals(design):
    """業務承認が要の見出しに残っている「（案）」の行。[(行ID, 設計項目, 本文)]"""
    cat = catalog.load(design)
    out = []
    for inst, name in sorted(catalog.design_files(design).items()):
        _, lines, _ = catalog.parse_design(open(os.path.join(design, name), encoding="utf-8").read())
        for _, num, text, under in lines:
            it = cat.items.get(under) or {}
            if num is not None and "（案）" in text and it.get("業務承認") == "要":
                # 行の頭でも途中でも（「…（年1回）（案）: …」のように文の途中に置いた（案）も見逃さない）
                out.append((catalog.line_id(inst, under, num), it.get("設計項目", ""), text.replace("（案）", "", 1).strip()))
    return out


def handled(r):
    """止める種別の行に、閉じる扱いがあるか（受け入れる・後で決める（issue と関門つき）・実装へ・直した・以前の「残す」）。
    「直した」が本当に根拠の行を変えたかは check が確かめる（fixed_problem）"""
    a = r["扱い"]
    return bool(re.match(r"^(受け入れる|残す)[:：]\s*\S", a) or DEFER_RE.match(a) or IMPL_RE.match(a) or FIXED_RE.match(a))


def deferred(rows):
    """「後で決める」の行。[(issue 番号, 関門, 行)]"""
    out = []
    for r in rows:
        m = DEFER_RE.match(r["扱い"])
        if m:
            out.append((int(m.group(1)), m.group(2), r))
    return out


def open_rows(rows, blocking=BLOCKING):
    """人のレビューを始める前に片付ける行: 止める種別で閉じる扱いがないもの、質問で issue がないもの（案内役も使う）"""
    return [r for r in rows
            if (r["種別"] in blocking and not handled(r))
            or (r["種別"] == "質問" and "issue" not in r["扱い"])]


def begin(root, design, kind="整合"):
    """点検を始めるときに、点検する設計書の指紋を記録に控える（stamp が比べる）"""
    k = KINDS[kind]
    path = os.path.join(root, k["record"])
    lines = []
    if os.path.exists(path):
        with open(path, encoding="utf-8") as fp:
            lines = [l for l in fp.read().splitlines() if not l.startswith(BEGIN)]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fp:
        fp.write("\n".join([BEGIN + fingerprint(design)] + lines) + "\n")
    print(f"{k['record']} に、点検する設計書の指紋を控えました。点検が終わったら stamp してください")
    return 0


def _short(changed):
    return f"変えた行 {len(changed)}: " + "・".join(sorted(changed)[:12]) + ("…" if len(changed) > 12 else "")


def reviewed_commit(root, design, recorded, limit=200):
    """設計書が記録の指紋（recorded）と同じだった、いちばん新しいコミット。見つからなければ None"""
    rel = os.path.relpath(design, root)
    revs = (_git(root, "rev-list", f"--max-count={limit}", "HEAD", "--", rel) or "").split()
    for rev in revs:  # rev の直後の設計書は、次に設計書を変えたコミットまで同じ
        files = design_at(root, design, rev)
        if files is not None and recorded in (_hash(files), _hash(files, legacy=True)):
            return rev
    return None


def confirmed_line(root, design, path, rng, who):
    """人が確かめた差分の行。A..B の外で設計書が変わっていれば止める"""
    with open(path, encoding="utf-8") as fp:
        recorded = next((l[len(HEAD):].strip() for l in fp.read().splitlines() if l.startswith(HEAD)), None)
    if rng:
        if ".." not in rng:
            sys.exit(f"--range は A..B の形で書いてください（{rng}）")
        a, b = rng.split("..", 1)
    else:
        if recorded is None:
            sys.exit("前の点検の記録に指紋がありません。人が確かめる差分の始め（前の点検のコミット）を --range A..B で書いてください")
        a = reviewed_commit(root, design, recorded)
        if a is None:
            sys.exit(f"前の点検の記録（指紋 {recorded}）と同じ設計書のコミットが見つかりません。--range A..B で書いてください")
        b = "HEAD"
    ca, cb = _commit(root, a), _commit(root, b or "HEAD")
    if not ca or not cb:
        sys.exit(f"コミットが見つかりません（{a}..{b}）")
    fa, fb = design_at(root, design, ca), design_at(root, design, cb)
    if recorded and recorded not in (_hash(fa), _hash(fa, legacy=True)):
        sys.exit(f"{ca[:7]} の設計書は、前の点検の記録（指紋 {recorded}）と違います。前の点検から {ca[:7]} までの変更を、"
                 "点検役も人も確かめていません。--range の始めを、前の点検の記録を付けたコミットにしてください（省くと探します）")
    if _hash(fb) != fingerprint(design):
        sys.exit(f"{cb[:7]} の後に設計書が変わっています（{cb[:7]} と今の設計書が違う）。確かめていない変更があるので記録は付けません。"
                 "後の変更も確かめて、--range の終わりを延ばしてください（コミットしていない変更はコミットしてから）")
    changed = changed_between(fa, fb)
    return CONFIRMED + f"{ca[:7]}..{cb[:7]}（確かめ: {who} {datetime.date.today().isoformat()}。{_short(changed)}）"


def stamp(root, design, kind="整合", diff_base=None, confirmed_by=None, rng=None):
    k = KINDS[kind]
    path = os.path.join(root, k["record"])
    if not os.path.exists(path):
        sys.exit(f"{k['record']} がありません。スキル {k['skill']} の結果（TSV）を先に保存してください")
    if rng and not confirmed_by:
        sys.exit("--range は --confirmed-by（差分を確かめた人の名前）と一緒に使います")
    who = confirmed_by and confirmed_by.strip()
    if confirmed_by is not None and (not who or re.search(r"\s", who)):
        sys.exit("--confirmed-by には、差分を確かめた人の名前を空白なしで書いてください")
    sure = confirmed_line(root, design, path, rng, who) if who else None
    with open(path, encoding="utf-8") as fp:
        raw = fp.read().splitlines()
    began = next((l[len(BEGIN):].strip() for l in raw if l.startswith(BEGIN)), None)
    now = fingerprint(design)
    if sure:
        pass  # 人が確かめた差分は begin を使わない（A..B と今の設計書を比べた）
    elif began is None:
        print(f"WARN  点検を始めたときの指紋がありません（begin{' --kind 技術' if kind == '技術' else ''} を点検の前に実行する）。"
              "点検した設計書と今の設計書が同じかを確かめられません", file=sys.stderr)
    elif not same_design(began, design):
        sys.exit(f"点検を始めたときと今とで、設計書が違います（始め {began}・今 {now}）。古い設計書を点検したか、点検の途中で設計書が"
                 f"変わりました。記録は付けません。今のブランチの最新で begin からやり直してください")
    lines = [l for l in raw if not l.startswith((HEAD, BEGIN, DIFF, CONFIRMED))]
    if not lines or not lines[0].startswith(COLUMNS[0]):
        lines.insert(0, "\t".join(COLUMNS))
    top = [HEAD + now]
    if diff_base:
        top.append(DIFF + f"{diff_base}..HEAD（{_short(changed_lines(root, design, diff_base))}）")
    if sure:
        top.append(sure)
    with open(path, "w", encoding="utf-8") as fp:
        fp.write("\n".join(top + lines) + "\n")
    print(f"{k['record']} に今の設計書の指紋を付けました。設計書と一緒にコミットしてください")
    return 0


def design_changed(root, base):
    """PR で設計書（docs/design/S-*.md）を変えたか"""
    try:
        out = subprocess.run(["git", "-C", root, "-c", "core.quotepath=off", "diff", "--name-only", f"{base}...HEAD", "--", "docs/design"],
                             capture_output=True, text=True, check=True).stdout
    except (subprocess.CalledProcessError, FileNotFoundError):
        return True  # 比べられないときは、変えたものとして扱う
    return any(os.path.basename(p).startswith("S-") and p.endswith(".md") for p in out.splitlines())


def _lines_of(text, inst):
    """設計書の本文から {行ID: 本文}"""
    _, lines, _ = catalog.parse_design(text)
    return {catalog.line_id(inst, under, num): t for _, num, t, under in lines if num is not None}


def _compare(old, now, out):
    for lid in now.keys() | old.keys():
        if lid not in old:
            out[lid] = "足した"
        elif lid not in now:
            out[lid] = "消した"
        elif old[lid] != now[lid]:
            out[lid] = "変えた"
    return out


def changed_lines(root, design, base):
    """base と今とで、足した・変えた・消した行。{行ID: "足した" | "変えた" | "消した"}"""
    out = {}
    for inst, name in sorted(catalog.design_files(design).items()):
        rel = os.path.relpath(os.path.join(design, name), root)
        now = _lines_of(open(os.path.join(design, name), encoding="utf-8").read(), inst)
        r = subprocess.run(["git", "-C", root, "show", f"{base}:{rel}"], capture_output=True, text=True)
        _compare(_lines_of(r.stdout, inst) if r.returncode == 0 else {}, now, out)
    return out


def changed_between(old_files, new_files):
    """2つの時点の設計書（design_at の形）で、足した・変えた・消した行"""
    out = {}
    for inst in old_files.keys() | new_files.keys():
        text = lambda f: f[inst][1].decode("utf-8", "replace") if inst in f else ""
        _compare(_lines_of(text(old_files), inst), _lines_of(text(new_files), inst), out)
    return out


def fixed_problem(root, design, record, r):
    """「直した: コミット」の行が、根拠の行を本当に変えたか。変えていれば None、問題があればその中身。
    比べる範囲は、そのコミットの前に記録を変えた最後のコミット（点検の記録を付けたところ）から、そのコミットまで。
    根拠の行ID の行が変わったか消えたか、見出しだけの ID ならその見出しの行が変わったか、同じ見出しに行を足したなら直したとみなす"""
    m = FIXED_RE.match(r["扱い"])
    if "確かめ" in m.group(2) and not WHO_RE.search(m.group(2)):
        return "確かめた人の書き方が違います（直した: コミット（確かめ: 名前 YYYY-MM-DD））"
    sha = _commit(root, m.group(1))
    if not sha:
        return f"コミット {m.group(1)} が見つかりません"
    if _git(root, "merge-base", "--is-ancestor", sha, "HEAD") is None:
        return f"コミット {m.group(1)} がこのブランチの履歴にありません（rebase で名前が変わったなら書き直す）"
    prev = (_git(root, "log", "-1", "--format=%H", f"{sha}^", "--", record) or "").strip() or _commit(root, f"{sha}^")
    old, new = (design_at(root, design, prev) if prev else {}), design_at(root, design, sha)
    if old is None or new is None:
        return f"コミット {m.group(1)} の設計書を読めません"
    changed = changed_between(old, new)
    ids = LINE_ID.findall(r["根拠の行ID"])
    heads = {i if i.count("/") == 1 else i.rsplit("/", 1)[0] for i in ids}
    hit = [c for c, how in changed.items()
           if c in ids or c.rsplit("/", 1)[0] in ids or (how == "足した" and c.rsplit("/", 1)[0] in heads)]
    if not ids or not hit:
        span = f"{prev[:7]}..{sha[:7]}" if prev else sha[:7]
        return f"根拠の行（{'・'.join(ids) or 'なし'}）は {span} で変わっていません（変えた行 {len(changed)}）"
    return None


SCOPE_DIRS = ("docs", "src", "test", "tests", "db", "harness")


def referrers(root, ids):
    """行ID を参照している場所。{行ID: ([行IDそのものの参照], {見出しIDだけの参照のファイル: 件数})}。docs/review は除く。
    行IDそのもの（S-xx-nnn/D-xxxxx/n）と、同じ書類の中の「D-xxxxx/n」「D-xxxxx の [n]」を拾う"""
    out = {lid: ([], {}) for lid in ids}
    pats = {}
    for lid in ids:
        inst, item, num = lid.split("/")
        pats[lid] = (re.compile(re.escape(lid) + r"(?!\d)"),
                     re.compile(rf"(?<![-\w]){item}/{num}(?!\d)|(?<![-\w]){item}[^\n]{{0,8}}\[{num}\]"),
                     re.compile(re.escape(f"{inst}/{item}") + r"(?!/\d)"), inst)
    for d in SCOPE_DIRS:
        for dirpath, dirnames, files in os.walk(os.path.join(root, d)):
            dirnames[:] = [x for x in dirnames if x not in (".git", "node_modules", "target", "review")]
            for f in files:
                path = os.path.join(dirpath, f)
                try:
                    text = open(path, encoding="utf-8").read()
                except (UnicodeDecodeError, OSError):
                    continue
                rel = os.path.relpath(path, root)
                for lid, (full, local, sect, inst) in pats.items():
                    own = rel.startswith("docs/design/") and os.path.basename(rel).startswith(inst + "_")
                    item, num = lid.split("/")[1:]
                    here = None  # 今いる見出し（同じ見出しの中の「[n]」は、その見出しの n 番の行を指す）
                    for n, line in enumerate(text.splitlines(), 1):
                        h = re.match(r"^##\s+(D-\d{5})", line)
                        if h:
                            here = h.group(1)
                        body = re.sub(r"^\s*-\s*\[\d+\]", "", line)
                        bare = own and here == item and re.search(rf"(?<![\w/])\[{num}\](?!\d)", body) \
                            and not re.search(r"D-\d{5}[^\n]{0,8}\[" + num + r"\]", body)
                        if full.search(line) or (own and local.search(line)) or bare:
                            out[lid][0].append((rel, n, line.strip()[:160]))
                        elif sect.search(line):
                            out[lid][1][rel] = out[lid][1].get(rel, 0) + 1
    return out


def scope(root, design, base):
    """差分の点検の材料。変えた行と、それを参照している場所（影響範囲）を出す。水平展開は点検役が考える"""
    changed = changed_lines(root, design, base)
    if not changed:
        print(f"{base} から設計書の行は変わっていません")
        return 0
    refs = referrers(root, list(changed))
    print(f"# 差分の点検の材料（{base}..HEAD）\n")
    print("観点はスキルの「差分の点検」（影響範囲・水平展開・揃い）。ここに出るのは機械で拾える参照だけ。水平展開は読んで考える。\n")
    for lid in sorted(changed):
        exact, sect = refs[lid]
        print(f"## {lid}（{changed[lid]}）")
        print("行を参照している場所：" + ("なし" if not exact else ""))
        for rel, n, line in exact[:30]:
            print(f"- {rel}:{n} {line}")
        if len(exact) > 30:
            print(f"- …ほか {len(exact) - 30} 件")
        if sect:
            print(f"同じ見出し（{lid.rsplit('/', 1)[0]}）を参照しているファイル：" + "、".join(
                f"{r}（{c}）" for r, c in sorted(sect.items(), key=lambda x: -x[1])[:8]) + ("…" if len(sect) > 8 else ""))
        print()
    return 0


def closing_problems(root, design, k, rows, before):
    """「直した」と人が確かめた差分を確かめる。向き先の記録（before）にすでにある行は、その PR で確かめたので見ない
    （squash でコミットが消えても、後の PR を止めない）。PR で足した以前の書き方には、新しい書き方を勧める（止めない）"""
    rec = k["record"]
    old = {(r["種別"], r["根拠の行ID"], r["扱い"]) for r in parse(before)[1]}
    out = []
    for r in rows:
        if (r["種別"], r["根拠の行ID"], r["扱い"]) in old:
            continue
        if FIXED_RE.match(r["扱い"]):
            why = fixed_problem(root, design, rec, r)
            if why:
                out.append((rec, f"{r['根拠の行ID']}（{r['種別']}）{r['扱い']}",
                            f"「直した」と書いたが、確かめられません: {why}",
                            "直したコミットを書き直す（根拠の行を変えたコミット）。直していないなら「直した」を外し、直すか、"
                            "直さないなら「受け入れる: 理由（決めた人・日付）」にしてください", k["ref"]))
        elif before and OLD_FIXED_RE.match(r["扱い"]):
            print(f"WARN  [COMMON-011] {rec} : {r['根拠の行ID']} 「{r['扱い'][:40]}」は、直したのに「受け入れる」と書いています。"
                  "次からは「直した: コミット（確かめ: 名前 YYYY-MM-DD）」と書く（受け入れるは直さないとき）", file=sys.stderr)
    path = os.path.join(root, rec)
    text = open(path, encoding="utf-8").read() if os.path.exists(path) else ""
    for line in text.splitlines():
        if line in before.splitlines():
            continue
        if line.startswith(CONFIRMED):
            m = CONFIRMED_RE.match(line)
            fp_ = parse(text)[0]
            fb = design_at(root, design, m.group(2)) if m and _commit(root, m.group(2)) else None
            if not m:
                why = "書き方が違います（stamp --confirmed-by が書く形でない）"
            elif fb is not None and fp_ not in (_hash(fb), _hash(fb, legacy=True)):
                why = f"記録の指紋が、確かめた範囲の終わり（{m.group(2)}）の設計書と違います"
            else:
                continue
            out.append((rec, line[:80], f"人が確かめた差分の行を確かめられません: {why}",
                        "手で書かず、python3 scripts/design/review_record.py stamp --confirmed-by 名前 [--range A..B] で付け直してください",
                        k["ref"]))
        elif before and line.startswith(OLD_CONFIRMED):
            print(f"WARN  [COMMON-011] {rec} : 「{line[:30]}…」は以前の書き方です。人が差分を確かめたときは、"
                  "stamp --confirmed-by 名前（--range A..B）で記録を付ける（範囲・人・日付が決まった形で残る）", file=sys.stderr)
    return out


def check(root, design):
    files = catalog.design_files(design)
    if not files:
        return 0
    in_pr = os.environ.get("TAZUNA_IS_PR") == "1"
    draft = os.environ.get("TAZUNA_PR_DRAFT", "").lower() in ("1", "true")
    base = os.environ.get("DESIGN_BASE_REF", "")
    strict = in_pr and not draft and (not base or design_changed(root, base))
    if in_pr and not strict and not draft:
        return 0  # 設計書を変えていない PR（実装・転記など）は見ない
    problems = []  # (記録, 内容, 理由, 直し方, 参照)
    now = fingerprint(design)
    for kind, k in KINDS.items():
        rec, opt = k["record"], " --kind 技術" if kind == "技術" else ""
        fp_, rows = read_record(os.path.join(root, rec))
        before = (_git(root, "show", f"{base}:{rec}") or "") if base else ""
        problems += closing_problems(root, design, k, rows, before)
        if fp_ is None:
            problems.append((rec, f"{k['name']}の記録がありません",
                             "人のレビューは、点検で見つかる問題を先につぶしてから始めます"
                             + ("（技術: 処理・データ・方式が業務の決定を満たし、本番で動き続けるか）" if kind == "技術" else ""),
                             f"点検役 {k['agent']}（スキル {k['skill']}）で点検し、結果の表を {rec} に保存して "
                             f"python3 scripts/design/review_record.py stamp{opt} を実行してください", k["ref"]))
        elif not same_design(fp_, design):
            problems.append((rec, f"{k['name']}の後に設計書が変わっています",
                             "記録は、点検したときの設計書に対するものです。直した後の設計書は点検されていません",
                             f"点検役 {k['agent']}（スキル {k['skill']}）で点検し直し、記録を書き直して stamp{opt} を実行してください"
                             "（前回の「扱い」は、同じ種別・根拠の行には引き継ぐ）。設計工程の出口の後に数行を直しただけなら、"
                             f"スキルの「差分の点検」で変えた行だけを点検し、stamp{opt} --diff origin/main で記録を付ける", k["ref"]))
        for r in open_rows(rows, k["blocking"]):
            kd = r["種別"]
            where = f"{r['根拠の行ID']}（{kd}）"
            if kd in k["blocking"]:
                problems.append((rec, f"{where} {r['指摘']}",
                                 f"「{kd}」は、残したまま実装に進むと手戻りになります",
                                 "設計書を直して点検し直すか（差分の点検で直ったと確かめたら「直した: コミット」）、"
                                 "直さないなら「扱い」の列に「受け入れる: 理由（決めた人・日付）」"
                                 "か「後で決める: #issue（関門: 設計工程の出口・実装の前・結合試験の前）」、"
                                 "仕組みの細部の話なら「実装へ: 行ID（テストの観点を書いた S-26 の行）」と書いてください", k["ref"]))
            else:
                problems.append((rec, f"{where} {r['指摘']}",
                                 "質問は業務で決めることです。issue にしないと、決まるまで追えません",
                                 "スキルが出した下書きで issue を作り、「扱い」の列に「issue: #番号」と書いてください", k["ref"]))
    foundation = bool(re.search(r"^[ \t>]*設計の段階[:：][ \t]*土台", os.environ.get("TAZUNA_PR_BODY", ""), re.M))
    props = pending_proposals(design)
    if foundation and props:
        print(f"WARN  [COMMON-011] 土台の PR なので、業務の見出しの（案）{len(props)} 行は止めない（分担して仕上げるときに確かめる）", file=sys.stderr)
        props = []
    for lid, item, text in props:
        problems.append((RECORD, f"{lid}（{item}）（案）{text}",
                         "「（案）」は AI が仮に置いた業務の判断で、まだ人が確かめていません。業務承認が要る見出しは、人が決めます",
                         "業務として正しければ「（案）」を外す。違えば書き直すか、決まっていなければ行を消して質問（issue）にする", REF))
    for rec, what, why, fix, ref in problems:
        if strict:
            print(f"ERROR [COMMON-011] {rec}\n  内容: {what}\n  理由: {why}\n  修正: {fix}\n  参照: {ref}", file=sys.stderr)
        else:
            print(f"WARN  [COMMON-011] {rec} : {what}（レビューを頼む前に直す）", file=sys.stderr)
    return 1 if strict and problems else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=["begin", "stamp", "check", "scope"])
    ap.add_argument("--base", help="scope: 比べる元（例 origin/main）")
    ap.add_argument("--diff", metavar="BASE", help="stamp: 差分の点検として、BASE からの変えた行を記録に残す")
    ap.add_argument("--kind", choices=list(KINDS), default="整合", help="stamp する記録（整合: 設計書の点検、技術: 技術の点検）")
    ap.add_argument("--confirmed-by", metavar="名前", help="stamp: 点検役の代わりに、この人が差分を読んで確かめた（人が確かめた差分の行を残す）")
    ap.add_argument("--range", metavar="A..B", help="stamp --confirmed-by: 人が確かめた差分（省くと、前の点検の記録のコミットから HEAD まで）")
    ap.add_argument("--root", default=os.environ.get("TAZUNA_ROOT") or os.getcwd())
    a = ap.parse_args()
    design = os.path.join(a.root, "docs", "design")
    if not os.path.isdir(design) or catalog.load(design) is None:
        return 0
    if a.command == "begin":
        return begin(a.root, design, a.kind)
    if a.command == "scope":
        if not a.base:
            sys.exit("scope には --base（比べる元。例 origin/main）が要ります")
        return scope(a.root, design, a.base)
    return stamp(a.root, design, a.kind, a.diff, a.confirmed_by, a.range) if a.command == "stamp" else check(a.root, design)


def implemented_lines(design):
    """業務承認が要の見出しで、AI が「（実装）」と言い切った行。[(行ID, 設計項目, 本文)]。人は抜き取りで確かめる"""
    cat = catalog.load(design)
    out = []
    for inst, name in sorted(catalog.design_files(design).items()):
        _, lines, _ = catalog.parse_design(open(os.path.join(design, name), encoding="utf-8").read())
        for _, num, text, under in lines:
            it = cat.items.get(under) or {}
            if num is not None and text.startswith(catalog.IMPLEMENTED) and it.get("業務承認") == "要":
                out.append((catalog.line_id(inst, under, num), it.get("設計項目", ""), text[len(catalog.IMPLEMENTED):].strip()))
    return out


LINE_ID = re.compile(r"S-\d{2}-\d{3}/D-\d{5}(?:/\d+)?")
FOLDED = re.compile(r"^書き戻した[:：]")


def impl_items(root):
    """点検で「実装へ」にした場面（種別「実装へ」の行と、扱いを「実装へ: 行ID」にした行）。{行ID か 見出しID: [場面]}。
    テスト仕様に書き戻した行（扱い「書き戻した: 行ID」）は除く。転記がこの場面を、指す行の転記先に添える"""
    out = {}
    for k in KINDS.values():
        _, rows = read_record(os.path.join(root, k["record"]))
        for r in rows:
            a = r["扱い"]
            if FOLDED.match(a):
                continue
            if r["種別"] == "実装へ":
                ids = LINE_ID.findall(r["根拠の行ID"])
                note = r["指摘"]
            elif IMPL_RE.match(a):
                ids = [i for i in LINE_ID.findall(a) if i.startswith("S-26-")]
                note = r["指摘"] + "（" + re.sub(r"^実装へ[:：]\s*", "", a) + "）"
            else:
                continue
            if ids:
                out.setdefault(ids[0], []).append(note)
    return out


if __name__ == "__main__":
    sys.exit(main())
