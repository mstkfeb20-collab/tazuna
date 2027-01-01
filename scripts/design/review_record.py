"""設計書の点検（整合: スキル base-design-review、技術: スキル base-tech-review）の結果を記録し、
レビューを始めてよいかを確かめる（COMMON-011）。

    python3 scripts/design/review_record.py begin               # 整合の点検を始めるときに実行する。記録のファイルを作り、指紋を控える
    python3 scripts/design/review_record.py stamp               # 整合の点検の結果を書いた後に実行する。今の指紋を記録に付ける
    python3 scripts/design/review_record.py begin --kind 技術   # 技術の点検を始めるとき
    python3 scripts/design/review_record.py stamp --kind 技術   # 技術の点検の結果を書いた後に実行する
    python3 scripts/design/review_record.py check               # Lint から呼ぶ（両方の記録を確かめる）
    python3 scripts/design/review_record.py scope --base origin/main   # 差分の点検の材料: 変えた行と、影響の範囲（参照している・参照される行）
    python3 scripts/design/review_record.py stamp --diff origin/main   # 差分の点検の結果を書いた後（記録に点検した範囲を残す）
    python3 scripts/design/review_record.py stamp --confirmed-by 名前 [--range A..B]   # 点検役の代わりに人が差分を読んで確かめた後
    python3 scripts/design/review_record.py begin --full [--kind 技術]  # 節目の全体の点検（docs/review/全体/日付_….tsv）
    python3 scripts/design/review_record.py path [--kind 技術]  # このブランチの記録のファイル
    python3 scripts/design/review_record.py migrate             # 前の形（1つのファイル）の記録を …/過去.tsv に移す

記録の置き場所（#51。複数人で並行して設計しても、記録のファイルがぶつからないように）:
  PR ごと   docs/review/設計書の点検/<ブランチ名>.tsv・docs/review/技術の点検/<ブランチ名>.tsv
            ブランチ名は、ファイル名に使えない文字（/ \\ : * ? " < > | 空白・制御文字）を _ にし、頭の . を取る。
            長すぎる名前（150 バイトを超える）は、前の 60 文字と元の名前の指紋 8 桁にする。「過去」は「過去_」にする。
            ブランチ名は TAZUNA_BRANCH・--branch、なければ git の今のブランチ、CI では GITHUB_HEAD_REF か
            CI_MERGE_REQUEST_SOURCE_BRANCH_NAME（CI_COMMIT_BRANCH）から取る。PR・MR の番号は記録を付ける時点でないことがあるので使わない
  全体      docs/review/全体/<日付>_設計書の点検.tsv・<日付>_技術の点検.tsv（設計工程の出口・機能のまとまりの終わりの全体の点検）
  過去      docs/review/設計書の点検/過去.tsv・docs/review/技術の点検/過去.tsv（移し替える前の1つのファイル。migrate が移す）
  前の形    docs/review/設計書の点検.tsv・docs/review/技術の点検.tsv。移し替えていない案件のために読む
            （PR で変えたなら、その PR の記録として前のとおり設計書全体の指紋で確かめる）。
            どの案件も移し替えたら、この道（LEGACY のつく所）を消す

指紋（どの設計書に対する点検か）:
  PR ごとの記録は「差分＋影響の範囲」から取る（# 点検した範囲の指紋）。範囲は、PR が変えた行（向き先との分かれ目と
  向き先の今の両方から違う行。main を取り込んだだけの行は入れない）と、その行が参照する行・その行を参照する行
  （設計書・モック・決定の記録。見出しごとの参照も。読み方は refs.py の Graph の1つだけ）。
  main を取り込んでも、範囲の行が変わらなければ古くならない。範囲の行を誰かが変えた・変えた行を指す行を誰かが足したら古くなる。
  比べる元は CI の DESIGN_BASE_REF、手元では記録に残した元（stamp の --base・--diff、なければ origin/main）。
  全体の記録・過去・前の形は、設計書全体の指紋（# 点検した設計書の指紋）。設計書のどこを変えても古くなる。
  どちらも「（案）」の印と人の決定の印は含めない（印を付け外ししただけで点検し直しにならない）。

差分の点検: 設計工程の出口の後に設計書を直した PR では、全体を点検し直さず、変えた行を起点に点検する
（観点はスキルの「差分の点検」。影響範囲・水平展開・揃い）。指紋の仕組みは同じ。

点検はレビューではない。書き手が人のレビューの前に使う道具で、件数は品質の指標にしない。
ここで確かめるのは「人のレビューを始めてよいか」（レビュー開始条件）だけ:
  - この PR の記録（上の PR ごとの記録。全体の点検をこの PR で足したなら、それでもよい）が、今の設計書に対するものである
  - この PR の記録と、この PR で変えた記録の、止める種別（整合: 食い違い・未定義・場合分けの抜け・書式の解釈・業務の混入、
    技術: 欠陥・容量の不足・未記載）の行は、直して点検し直すか、「扱い」に次のどれかがある
    （「残す: 理由」は「受け入れる」として読む。以前の書き方）
      受け入れる: 理由（決めた人・日付）            … やらないと決めて閉じる
      後で決める: #issue（関門）                   … 本当に後回し。関門は 設計工程の出口・実装の前・結合試験の前 のどれか
      実装へ: 行ID（テストの観点を書いた S-26 の行）  … 仕組みの細部の話なので実装で決め、テストで確かめる。保証とテストの観点は設計書にある
                                                     （場面は転記が行ID の転記先に「点検から（実装で確かめる）」として添える）
      書き戻した: 行ID                               … 「実装へ」の場面をテスト仕様の行（行ID）に書き戻した。転記で添えるのをやめる
      直した: コミット（確かめ: 名前 YYYY-MM-DD）      … 設計書を直した。差分の点検の点検役か人が、直ったと確かめた。（確かめ: …）は人が確かめたとき
                                                     check は、根拠の行ID の行（または同じ見出しに足した行）が、そのコミットで
                                                     （前に記録を変えたコミットからそのコミットまでに）変わったかを機械で確かめ、変わっていなければ止める
    「後で決める」は、関門までに issue を閉じる。設計工程の出口の関門は案内役が出口の判定で数える
    ほかの記録（ほかの PR・全体・過去）に閉じていない行があれば、警告で数を出す（止めるのはその記録の PR で済んでいる）
  - 質問の行は、「扱い」に次のどれかがある（業務の決定は、人が答えた記録か issue で追う）
      issue: #番号                                  … すぐには決まらない。issue で追う
      決定: DR-0003（いくつかなら 決定: DR-0003・DR-0004） … 人が答え、案内役が決定の記録（docs/design/decisions.md）に書いた
                                                     check は、その番号が決定の記録にあり、行の形が正しく、日付が点検を始めた日
                                                     （# 点検を始めた日・全体の記録のファイル名の日付・記録を足したコミットの日の、いちばん前）
                                                     より前でないかを確かめ、違えば止める。点検を始めた日が分からない記録では、あるかだけを見る
  - 業務承認が要の見出しに「（案）」の行が残っていない（AI が仮に置いた業務の判断を、人が確かめて「（案）」を外してある）
    ただし、PR の本文に「設計の段階: 土台」の行がある PR（複数人で分担する前に、全体のドラフトを土台として入れる PR）では、
    （案）は警告にする（（案）は転記されても未決になり、実装されない）。点検の記録の確認はそのまま

記録の形（TSV。# の行は begin と stamp が書く）:
  # 点検した範囲の指紋: <指紋>（比べる元 <元>。変えた行 n・範囲 m 行）  … PR ごとの記録
  # 点検を始めた日: YYYY-MM-DD                                       … begin が書き、stamp が残す（質問を閉じた決定の日と比べる）
  # 点検した設計書の指紋: <指紋>                                     … 全体・過去・前の形（変えた行がないときの PR ごとの記録も）
  # 差分の点検: <比べる元>..HEAD（変えた行 …）                      … stamp --diff のとき
  # 人が確かめた差分: <A>..<B>（確かめ: 名前 YYYY-MM-DD。変えた行 …）  … stamp --confirmed-by のとき
  種別	根拠の行ID	指摘	扱い

人が確かめた差分（stamp --confirmed-by）: 点検し直し（1回まで）の後に残った止める種別を直し、点検役の代わりに人が差分を読んで
確かめたときに使う。A は前の点検の記録と同じ指紋のコミット（省くと探す）、B は今と同じ指紋のコミット（省くと HEAD）。
A..B の外で（範囲の指紋なら範囲の行が）変わっていれば記録を付けない。付けた後に変われば、ほかの stamp と同じく check が止める。

begin と stamp: 点検を始めるときに begin で記録のファイルを作って指紋を控え、stamp はそれと今を比べる。違えば、
古い設計書を点検したか、点検の途中で設計書が変わったので、記録を付けずに止める（点検し直す）。

止めるのは PR で設計書（docs/design/S-*.md）を変えたときだけ。ドラフトの PR と手元では警告にする（書いている途中は止めない）。
"""
import argparse
import datetime
import glob
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import catalog  # noqa: E402

REVIEW = "docs/review"
RECORD = "docs/review/設計書の点検.tsv"  # LEGACY: 前の形（1つのファイル）。（案）の行の問題もこの名前で出す
FULL_DIR = "docs/review/全体"
PAST = "過去"
HEAD = "# 点検した設計書の指紋: "
RANGE = "# 点検した範囲の指紋: "
RANGE_RE = re.compile(r"^# 点検した範囲の指紋: ([0-9a-f]{12})(?:（比べる元 ([^。）\s]+))?")
BEGIN = "# 点検を始めた設計書の指紋: "
BEGIN_RANGE = "# 点検を始めた範囲の指紋: "
DIFF = "# 差分の点検: "
CONFIRMED = "# 人が確かめた差分: "
BEGAN_DAY = "# 点検を始めた日: "  # begin が書く（stamp は残す）。質問を「決定: DR-xxxx」で閉じたときに、決定の日と比べる
DECIDE_RE = re.compile(r"^決定[:：]\s*(DR-\d{4}(?:\s*[・、,]\s*DR-\d{4})*)(?!\d)")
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
TOP = (HEAD, RANGE, BEGIN, BEGIN_RANGE, DIFF, CONFIRMED)

# 点検の種類。整合（書類どうしの噛み合い）と技術（処理・データ・方式が業務の決定を満たし、本番で動き続けるか）
KINDS = {
    "整合": {"dir": "docs/review/設計書の点検", "legacy": RECORD, "blocking": BLOCKING, "skill": "base-design-review",
             "agent": "design-check", "name": "設計書の点検", "ref": REF},
    "技術": {"dir": "docs/review/技術の点検", "legacy": "docs/review/技術の点検.tsv", "blocking": ("欠陥", "容量の不足", "未記載"),
             "skill": "base-tech-review", "agent": "tech-check", "name": "技術の点検",
             "ref": ".github/skills/base-tech-review/SKILL.md"},
}


# ---------------------------------------------------------------- 記録のファイル

UNSAFE = re.compile(r'[\\/:*?"<>|\s\x00-\x1f]')


def record_name(branch):
    """ブランチ名から記録のファイル名（.tsv を除く）。ファイル名に使えない文字は _ にする"""
    s = UNSAFE.sub("_", branch.strip()).lstrip(".") or "_"
    if len(s.encode("utf-8")) > 150:
        s = s[:60] + "_" + hashlib.sha1(branch.encode("utf-8")).hexdigest()[:8]
    return s + "_" if s == PAST else s


def current_branch(root):
    """記録の名前にするブランチ。TAZUNA_BRANCH、git の今のブランチ、CI の変数の順。分からなければ None"""
    if os.environ.get("TAZUNA_BRANCH"):
        return os.environ["TAZUNA_BRANCH"]
    out = _git(root, "symbolic-ref", "--short", "-q", "HEAD")
    if out and out.strip():
        return out.strip()
    here = os.path.realpath(root)
    for v, home in (("GITHUB_HEAD_REF", "GITHUB_WORKSPACE"), ("CI_MERGE_REQUEST_SOURCE_BRANCH_NAME", "CI_PROJECT_DIR"),
                    ("CI_COMMIT_BRANCH", "CI_PROJECT_DIR")):
        # CI の変数は、CI が取ってきたリポジトリのときだけ使う（CI の中で別の場所を見る自己テストに効かせない）
        if os.environ.get(v) and (not os.environ.get(home) or os.path.realpath(os.environ[home]) == here):
            return os.environ[v]
    return None


def own_path(kind, branch):
    return f"{KINDS[kind]['dir']}/{record_name(branch)}.tsv"


def full_path(kind, day=None):
    return f"{FULL_DIR}/{day or datetime.date.today().isoformat()}_{KINDS[kind]['name']}.tsv"


def full_records(root, kind):
    return sorted(os.path.relpath(p, root).replace(os.sep, "/")
                  for p in glob.glob(os.path.join(root, FULL_DIR, f"*_{KINDS[kind]['name']}.tsv")))


def records(root, kind):
    """その種類の記録のファイル（リポジトリからのパス）。前の形・PR ごと（過去を含む）・全体"""
    k = KINDS[kind]
    out = [k["legacy"]] if os.path.isfile(os.path.join(root, k["legacy"])) else []  # LEGACY
    out += sorted(os.path.relpath(p, root).replace(os.sep, "/") for p in glob.glob(os.path.join(root, k["dir"], "*.tsv")))
    return out + full_records(root, kind)


def per_pr(path):
    """PR ごとの記録か（範囲の指紋を使う）。過去・全体・前の形は違う"""
    return any(path.startswith(k["dir"] + "/") for k in KINDS.values()) and os.path.basename(path) != PAST + ".tsv"


def is_full(path):
    return path.startswith(FULL_DIR + "/")


def all_rows(root, kind):
    """その種類の記録の全部の行"""
    out = []
    for p in records(root, kind):
        out += read_record(os.path.join(root, p))[1]
    return out


def resolve(root, kind, branch=None, full=False, creating=False):
    """begin・stamp が書く記録。creating（begin）なら作る所、そうでなければ今ある所"""
    if full:
        if creating:
            return full_path(kind)
        got = [p for p in full_records(root, kind)]
        if not got:
            sys.exit(f"全体の点検の記録がありません。begin --full{' --kind 技術' if kind == '技術' else ''} から始めてください")
        return got[-1]
    branch = branch or current_branch(root)
    legacy = KINDS[kind]["legacy"]
    if branch:
        p = own_path(kind, branch)
        if creating or os.path.isfile(os.path.join(root, p)) or not os.path.isfile(os.path.join(root, legacy)):
            return p
        return legacy  # LEGACY: begin を使わずに前の形のファイルへ結果を書いた
    if os.path.isfile(os.path.join(root, legacy)):
        return legacy  # LEGACY: git でないなど、ブランチが分からない
    sys.exit("ブランチ名が分かりません。--branch ブランチ名（か TAZUNA_BRANCH）を付けてください")


# ---------------------------------------------------------------- 指紋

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
    if not rev:
        return None
    out = _git(root, "rev-parse", "--verify", "-q", f"{rev}^{{commit}}")
    return out.strip() if out else None


def default_base(root):
    """比べる元の既定。CI の DESIGN_BASE_REF、なければ origin/main か main"""
    for b in (os.environ.get("DESIGN_BASE_REF"), "origin/main", "main"):
        if b and _commit(root, b):
            return b
    return None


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


def _norm(text):
    """範囲の指紋に入れる本文。（案）と人の決定の印・行の頭の（実装）は入れない（refs.norm と同じ）"""
    import refs
    return refs.norm(text.replace("（案）", ""))


def impact(root, base, tree=None, head="HEAD"):
    """差分の点検の影響の範囲と、その指紋。比べられなければ None。
    {"fp", "seeds": {変えた行: 状態}, "ids": 範囲の行と場所, "graph", "base"}。
    変えた行は、向き先との分かれ目と比べて変わり、向き先の今とも違う行（main を取り込んだだけの行は入れない）。
    印（（案）・人の決定）だけを変えた行は入れない。範囲は、変えた行・それが参照する行（見出しごとなら見出しの行すべて）・
    それを参照する行と場所（見出しごとの参照も）。上流の変更の提案（docs/proposals）は入れない。
    tree はある時点の写し（そのときは head にその時点のコミット）"""
    import refs
    tip, h = _commit(root, base), _commit(root, head)
    if not tip or not h:
        return None
    mb = (_git(root, "merge-base", h, tip) or "").strip()
    if not mb:
        return None
    graph = refs.Graph(tree or root, code=False)
    ch = refs.changes(root, graph, mb, exact=True)
    at_tip = ch if mb == tip else refs.changes(root, graph, tip, exact=True)
    seeds = {i: s for i, s in ch.items() if s != "印を変えた" and at_tip.get(i, "印を変えた") != "印を変えた"}
    lines_of = {}
    for nid, nd in graph.nodes.items():
        if nd["kind"] == "line":
            lines_of.setdefault(f"{nd['doc']}/{nd['item']}", []).append(nid)
    ids = set(seeds)
    for s in seeds:
        for e in graph.frm(s):
            ids.add(e["to"])
            if e["kind"] == "heading":
                ids.update(lines_of.get(e["to"], ()))
        ids.update(e["from"] for e in graph.to(s))
    ids = {i for i in ids if not graph.nodes.get(i, {}).get("file", "").startswith("docs/proposals/")}
    entries = set()
    for i in ids:
        nd = graph.nodes.get(i)
        if nd is None:
            entries.add(f"{i}\t（ない）")
        elif nd["kind"] == "place":  # モックのコメントは行番号でなく中身で（上に行を足しただけで変わらないように）
            entries.add(f"{nd['file']}\t{_norm(nd['text'])}")
        else:
            entries.add(f"{i}\t{_norm(nd['text'])}")
    fp = hashlib.sha1("\n".join(sorted(entries)).encode("utf-8")).hexdigest()[:12]
    return {"fp": fp, "seeds": seeds, "ids": ids, "graph": graph, "base": base}


def stamp_line(st):
    if st["form"] == "range":
        return RANGE + f"{st['fp']}（比べる元 {st['base']}。変えた行 {st['seeds']}・範囲 {st['size']} 行）"
    return HEAD + st["fp"]


def now_stamp(root, design, path, base):
    """記録の形に合わせた今の指紋。({"form", "fp", …}, impact か None)。
    PR ごとの記録で比べる元があり変えた行があれば範囲の指紋、そうでなければ設計書全体の指紋"""
    if per_pr(path) and base:
        im = impact(root, base)
        if im and im["seeds"]:
            return {"form": "range", "fp": im["fp"], "base": base, "seeds": len(im["seeds"]), "size": len(im["ids"])}, im
    return {"form": "whole", "fp": fingerprint(design)}, None


def fresh(root, design, st, base=None):
    """記録の指紋（st）が今と同じか"""
    if st["form"] == "whole":
        return same_design(st["fp"], design)
    im = impact(root, base or st.get("base") or default_base(root))
    return bool(im) and im["fp"] == st["fp"]


def _export(root, rev, dest):
    """rev の設計書（docs/design・docs/proposals）を dest に書き出す"""
    for sub in ("docs/design", "docs/proposals"):
        if not (_git(root, "ls-tree", "-d", rev, sub) or "").strip():
            continue
        a = subprocess.run(["git", "-C", root, "archive", rev, sub], capture_output=True)
        subprocess.run(["tar", "-x", "-C", dest], input=a.stdout, capture_output=True)


def matches_at(root, design, st, rev, base=None):
    """rev のときの設計書が、記録の指紋（st）と同じか"""
    if st["form"] == "whole":
        files = design_at(root, design, rev)
        return files is not None and st["fp"] in (_hash(files), _hash(files, legacy=True))
    tmp = tempfile.mkdtemp()
    try:
        _export(root, rev, tmp)
        im = impact(root, base or st.get("base") or default_base(root), tree=tmp, head=rev)
        return bool(im) and im["fp"] == st["fp"]
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ---------------------------------------------------------------- 記録を読む

def read_record(path):
    """(指紋 or None, [行の辞書])。指紋は {"form": "whole" | "range", "fp", "base"}"""
    if not os.path.exists(path):
        return None, []
    with open(path, encoding="utf-8") as fp:
        return parse(fp.read())


def parse(text):
    """記録の中身から (指紋 or None, [行の辞書])"""
    st, rows = None, []
    for raw in text.splitlines():
        if raw.startswith(HEAD):
            st = {"form": "whole", "fp": raw[len(HEAD):].strip()}
            continue
        m = RANGE_RE.match(raw)
        if m:
            st = {"form": "range", "fp": m.group(1), "base": m.group(2)}
            continue
        if not raw.strip() or raw.startswith("#"):
            continue
        cols = raw.split("\t")
        if cols[0] == COLUMNS[0]:
            continue
        cols += [""] * (len(COLUMNS) - len(cols))
        rows.append(dict(zip(COLUMNS, [c.strip() for c in cols])))
    return st, rows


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


def decided(r):
    """質問の行を閉じた決定の記録の番号（「決定: DR-0003・DR-0004」）。なければ []"""
    m = DECIDE_RE.match(r["扱い"])
    return re.findall(r"DR-\d{4}", m.group(1)) if m else []


def open_rows(rows, blocking=BLOCKING):
    """人のレビューを始める前に片付ける行: 止める種別で閉じる扱いがないもの、質問で issue も決定の記録の番号もないもの（案内役も使う）。
    決定の記録の番号が本当にあるかは check が確かめる（decision_problems）"""
    return [r for r in rows
            if (r["種別"] in blocking and not handled(r))
            or (r["種別"] == "質問" and "issue" not in r["扱い"] and not decided(r))]


# ---------------------------------------------------------------- begin・stamp

def _began(lines):
    """begin が控えた指紋。(form, fp) か None"""
    for l in lines:
        if l.startswith(BEGIN):
            return "whole", l[len(BEGIN):].strip()
        if l.startswith(BEGIN_RANGE):
            return "range", l[len(BEGIN_RANGE):].strip()[:12]
    return None


def begin(root, design, kind="整合", full=False, branch=None, base=None):
    """点検を始めるときに、記録のファイルを作り（あればそのまま）、点検する設計書の指紋を控える（stamp が比べる）"""
    rec = resolve(root, kind, branch, full, creating=True)
    path = os.path.join(root, rec)
    st, _ = now_stamp(root, design, rec, base or default_base(root))
    lines = []
    if os.path.exists(path):
        with open(path, encoding="utf-8") as fp:
            lines = [l for l in fp.read().splitlines() if not l.startswith((BEGIN, BEGIN_RANGE))]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    mark = BEGIN_RANGE + f"{st['fp']}（比べる元 {st['base']}）" if st["form"] == "range" else BEGIN + st["fp"]
    # 点検を始めた日は最初の begin の日のまま（点検し直しで引き継いだ質問の決定を、後の日と比べない）
    day = [] if any(l.startswith(BEGAN_DAY) for l in lines) else [BEGAN_DAY + datetime.date.today().isoformat()]
    with open(path, "w", encoding="utf-8") as fp:
        fp.write("\n".join([mark] + day + lines) + "\n")
    print(f"{rec} に、点検する設計書の指紋を控えました。点検の結果の表をこのファイルに書き、終わったら stamp してください")
    return 0


def _short(changed):
    return f"変えた行 {len(changed)}: " + "・".join(sorted(changed)[:12]) + ("…" if len(changed) > 12 else "")


def reviewed_commit(root, design, st, base=None, limit=200):
    """設計書が記録の指紋（st）と同じだった、いちばん新しいコミット。見つからなければ None"""
    rel = os.path.relpath(design, root)
    if st["form"] == "range":
        limit = min(limit, 40)  # 範囲の指紋はコミットごとに網を作り直すので、近くだけを探す
    revs = (_git(root, "rev-list", f"--max-count={limit}", "HEAD", "--", rel) or "").split()
    for rev in revs:  # rev の直後の設計書は、次に設計書を変えたコミットまで同じ
        if matches_at(root, design, st, rev, base):
            return rev
    return None


def confirmed_line(root, design, path, rng, who, base):
    """人が確かめた差分の行。A..B の外で（範囲の指紋なら範囲の行が）変わっていれば止める"""
    with open(path, encoding="utf-8") as fp:
        recorded = parse(fp.read())[0]
    if rng:
        if ".." not in rng:
            sys.exit(f"--range は A..B の形で書いてください（{rng}）")
        a, b = rng.split("..", 1)
    else:
        if recorded is None:
            sys.exit("前の点検の記録に指紋がありません。人が確かめる差分の始め（前の点検のコミット）を --range A..B で書いてください")
        a = reviewed_commit(root, design, recorded, base)
        if a is None:
            sys.exit(f"前の点検の記録（指紋 {recorded['fp']}）と同じ設計書のコミットが見つかりません。--range A..B で書いてください")
        b = "HEAD"
    ca, cb = _commit(root, a), _commit(root, b or "HEAD")
    if not ca or not cb:
        sys.exit(f"コミットが見つかりません（{a}..{b}）")
    if recorded and not matches_at(root, design, recorded, ca, base):
        sys.exit(f"{ca[:7]} の設計書は、前の点検の記録（指紋 {recorded['fp']}）と違います。前の点検から {ca[:7]} までの変更を、"
                 "点検役も人も確かめていません。--range の始めを、前の点検の記録を付けたコミットにしてください（省くと探します）")
    now = now_stamp(root, design, os.path.relpath(path, root).replace(os.sep, "/"), base)[0]
    if not matches_at(root, design, now, cb, base):
        sys.exit(f"{cb[:7]} の後に設計書が変わっています（{cb[:7]} と今の設計書が違う）。確かめていない変更があるので記録は付けません。"
                 "後の変更も確かめて、--range の終わりを延ばしてください（コミットしていない変更はコミットしてから）")
    changed = changed_between(design_at(root, design, ca), design_at(root, design, cb))
    return CONFIRMED + f"{ca[:7]}..{cb[:7]}（確かめ: {who} {datetime.date.today().isoformat()}。{_short(changed)}）"


def stamp(root, design, kind="整合", diff_base=None, confirmed_by=None, rng=None, full=False, branch=None, base=None):
    rec = resolve(root, kind, branch, full)
    path = os.path.join(root, rec)
    k = KINDS[kind]
    if not os.path.exists(path):
        sys.exit(f"{rec} がありません。begin{' --kind 技術' if kind == '技術' else ''} で始め、スキル {k['skill']} の結果（TSV）をそこに保存してください")
    if rng and not confirmed_by:
        sys.exit("--range は --confirmed-by（差分を確かめた人の名前）と一緒に使います")
    who = confirmed_by and confirmed_by.strip()
    if confirmed_by is not None and (not who or re.search(r"\s", who)):
        sys.exit("--confirmed-by には、差分を確かめた人の名前を空白なしで書いてください")
    base = diff_base or base or default_base(root)
    sure = confirmed_line(root, design, path, rng, who, base) if who else None
    with open(path, encoding="utf-8") as fp:
        raw = fp.read().splitlines()
    began = _began(raw)
    now, im = now_stamp(root, design, rec, base)
    opt = " --kind 技術" if kind == "技術" else ""
    if sure:
        pass  # 人が確かめた差分は begin を使わない（A..B と今を比べた）
    elif began is None:
        print(f"WARN  点検を始めたときの指紋がありません（begin{opt} を点検の前に実行する）。"
              "点検した設計書と今の設計書が同じかを確かめられません", file=sys.stderr)
    elif began[0] != now["form"] or (began[1] != now["fp"] if now["form"] == "range" else not same_design(began[1], design)):
        sys.exit(f"点検を始めたときと今とで、設計書が違います（始め {began[1]}・今 {now['fp']}）。古い設計書を点検したか、点検の途中で設計書が"
                 f"変わりました。記録は付けません。今のブランチの最新で begin{opt} からやり直してください")
    lines = [l for l in raw if not l.startswith(TOP) and not RANGE_RE.match(l)]
    day = [l for l in lines if l.startswith(BEGAN_DAY)][:1]
    lines = [l for l in lines if not l.startswith(BEGAN_DAY)]
    if not lines or not lines[0].startswith(COLUMNS[0]):
        lines.insert(0, "\t".join(COLUMNS))
    top = [stamp_line(now)] + day
    if diff_base:
        seeds = (im or impact(root, diff_base) or {}).get("seeds", {})
        top.append(DIFF + f"{diff_base}..HEAD（{_short(seeds)}）")
    if sure:
        top.append(sure)
    with open(path, "w", encoding="utf-8") as fp:
        fp.write("\n".join(top + lines) + "\n")
    what = "変えた行と影響の範囲の指紋" if now["form"] == "range" else "今の設計書の指紋"
    print(f"{rec} に{what}を付けました。設計書と一緒にコミットしてください")
    return 0


# ---------------------------------------------------------------- 比べる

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


def changed_between(old_files, new_files):
    """2つの時点の設計書（design_at の形）で、足した・変えた・消した行"""
    out = {}
    old_files, new_files = old_files or {}, new_files or {}
    for inst in old_files.keys() | new_files.keys():
        text = lambda f: f[inst][1].decode("utf-8", "replace") if inst in f else ""
        _compare(_lines_of(text(old_files), inst), _lines_of(text(new_files), inst), out)
    return out


def fixed_problem(root, design, paths, r):
    """「直した: コミット」の行が、根拠の行を本当に変えたか。変えていれば None、問題があればその中身。
    比べる範囲は、そのコミットの前に記録（paths のどれか）を変えた最後のコミット（点検の記録を付けたところ）から、そのコミットまで。
    根拠の行ID の行が変わったか消えたか、見出しだけの ID ならその見出しの行が変わったか、同じ見出しに行を足したなら直したとみなす"""
    m = FIXED_RE.match(r["扱い"])
    if "確かめ" in m.group(2) and not WHO_RE.search(m.group(2)):
        return "確かめた人の書き方が違います（直した: コミット（確かめ: 名前 YYYY-MM-DD））"
    sha = _commit(root, m.group(1))
    if not sha:
        return f"コミット {m.group(1)} が見つかりません"
    if _git(root, "merge-base", "--is-ancestor", sha, "HEAD") is None:
        return f"コミット {m.group(1)} がこのブランチの履歴にありません（rebase で名前が変わったなら書き直す）"
    prev = (_git(root, "log", "-1", "--format=%H", f"{sha}^", "--", *paths) or "").strip() or _commit(root, f"{sha}^")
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


# ---------------------------------------------------------------- 差分の点検の材料

def transcribed(root):
    """転記先（要件・作業一覧）で行を指している所。{行ID か 見出しID: [(ファイル, 行番号)]}（読み方は code_refs の1つ）"""
    import code_refs
    out = {}
    for pat in ("docs/requirements/**/*.md", "docs/tasks/**/*.md"):
        for p in sorted(glob.glob(os.path.join(root, pat), recursive=True)):
            text = code_refs.read(p) or ""
            rel = os.path.relpath(p, root).replace(os.sep, "/")
            for n, to, _ in code_refs.comment_refs(text, rel):
                out.setdefault(to, []).append((rel, n))
    return out


def scope(root, design, base):
    """差分の点検の材料。変えた行と、影響の範囲（参照している行・参照される行。記録の指紋を取る範囲と同じ）、
    転記先とコード（1段）を出す。水平展開は点検役が考える"""
    import code_refs
    import refs
    im = impact(root, base)
    if im is None:
        sys.exit(f"比べる元 {base} が見つかりません（git fetch してから。例 --base origin/main）")
    seeds, graph = im["seeds"], im["graph"]
    if not seeds:
        print(f"{base} から設計書の行は変わっていません")
        return 0
    graph.code = code_refs.scan(root)
    for c in graph.code:
        c["state"] = graph.state(c["to"], c["kind"])
    tr = transcribed(root)
    print(f"# 差分の点検の材料（{base}..HEAD）\n")
    print("観点はスキルの「差分の点検」（影響範囲・水平展開・揃い）。ここに出るのは機械で拾える参照だけ。水平展開は読んで考える。")
    print(f"影響の範囲（変えた行 {len(seeds)}・範囲 {len(im['ids'])} 行と場所）は、記録の指紋を取る範囲と同じ。"
          "ここに入る行を、ほかの PR が変えると点検し直しになる。\n")
    for lid in sorted(seeds):
        print(f"## {lid}（{seeds[lid]}）")
        to = sorted(graph.to(lid), key=lambda e: (e["kind"] == "heading", e["from"]))
        print("行を参照している場所：" + ("なし" if not to else ""))
        for e in to[:30]:
            print(refs.show(graph, e, "from"))
        if len(to) > 30:
            print(f"- …ほか {len(to) - 30} 件")
        frm = graph.frm(lid)
        if frm:
            print("この行が参照している行：")
            for e in frm[:30]:
                print(refs.show(graph, e, "to"))
        head = lid.rsplit("/", 1)[0] if lid.count("/") == 2 else lid
        places = tr.get(lid, []) + [(f, n) for f, n in tr.get(head, [])]
        if places:
            print("転記先（要件・作業一覧）：" + "、".join(f"{f}:{n}" for f, n in places[:12]) + ("…" if len(places) > 12 else ""))
        for row in refs.show_code(graph, lid, False):
            print(row)
        print()
    return 0


# ---------------------------------------------------------------- check

def _before(root, base, rec):
    """向き先にあった記録の中身。過去.tsv が向き先になければ、前の形のファイル（移し替えの PR の後の最初の PR）"""
    if not base:
        return ""
    got = _git(root, "show", f"{base}:{rec}")
    if got is None and os.path.basename(rec) == PAST + ".tsv":
        legacy = next((k["legacy"] for k in KINDS.values() if rec.startswith(k["dir"] + "/")), None)
        got = _git(root, "show", f"{base}:{legacy}") if legacy else None
    return got or ""


def _history(rec):
    """記録を変えたコミットを探すパス（過去.tsv は移す前の前の形のファイルも）"""
    if os.path.basename(rec) == PAST + ".tsv":
        return [rec] + [k["legacy"] for k in KINDS.values() if rec.startswith(k["dir"] + "/")]
    return [rec]


def closing_problems(root, design, k, rec, rows, before, base):
    """「直した」と人が確かめた差分を確かめる。向き先の記録（before）にすでにある行は、その PR で確かめたので見ない
    （squash でコミットが消えても、後の PR を止めない）。PR で足した以前の書き方には、新しい書き方を勧める（止めない）"""
    old = {(r["種別"], r["根拠の行ID"], r["扱い"]) for r in parse(before)[1]}
    out = []
    for r in rows:
        if (r["種別"], r["根拠の行ID"], r["扱い"]) in old:
            continue
        if FIXED_RE.match(r["扱い"]):
            why = fixed_problem(root, design, _history(rec), r)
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
            st = parse(text)[0]
            if not m:
                why = "書き方が違います（stamp --confirmed-by が書く形でない）"
            elif st and _commit(root, m.group(2)) and not matches_at(root, design, st, m.group(2), base):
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


def began_on(root, rec):
    """点検を始めた日（YYYY-MM-DD）。分からなければ None。
    # 点検を始めた日・全体の記録のファイル名の日付・記録のファイルを足したコミットの日のうち、いちばん前"""
    days = []
    path = os.path.join(root, rec)
    if os.path.exists(path):
        for l in open(path, encoding="utf-8").read().splitlines():
            if l.startswith(BEGAN_DAY) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", l[len(BEGAN_DAY):].strip()):
                days.append(l[len(BEGAN_DAY):].strip())
    m = re.match(r"(\d{4}-\d{2}-\d{2})_", os.path.basename(rec))
    if is_full(rec) and m:
        days.append(m.group(1))
    added = (_git(root, "log", "--diff-filter=A", "--format=%as", "--", rec) or "").split()
    if added:
        days.append(added[-1])
    return min(days) if days else None


def decision_problems(root, k, rec, rows, before):
    """質問の行を「決定: DR-xxxx」で閉じたとき、その番号が決定の記録にあり、形が正しく、点検を始めた日より前の決定でないか。
    向き先の記録（before）にすでにある行は、その PR で確かめたので見ない"""
    import decisions
    old = {(r["種別"], r["根拠の行ID"], r["扱い"]) for r in parse(before)[1]}
    todo = [r for r in rows if r["種別"] == "質問" and decided(r) and (r["種別"], r["根拠の行ID"], r["扱い"]) not in old]
    if not todo:
        return []
    got, bad, exists = decisions.load_record(root)
    bad_lines = {n: what for n, what in bad}
    day = began_on(root, rec)
    out = []
    fix = ("人の答えを決定の記録（docs/design/decisions.md）に1行足し（番号・日付・決めた人・決めたこと・根拠）、"
           "「扱い」にその番号を「決定: DR-xxxx」と書く。すぐ決まらないなら issue を作り「issue: #番号」と書く")
    for r in todo:
        at = f"{r['根拠の行ID']}（質問）{r['扱い']}"
        for did in decided(r):
            row = got.get(did)
            if not exists:
                why = f"決定の記録（{decisions.RECORD}）がありません"
            elif row is None:
                why = f"{did} が決定の記録にありません"
            elif row["line"] in bad_lines:
                why = f"{did} の行の形が違います（{bad_lines[row['line']]}）"
            elif day and re.fullmatch(r"\d{4}-\d{2}-\d{2}", row["date"]) and row["date"] < day:
                why = f"{did} の日付 {row['date']} が、点検を始めた日 {day} より前です（この質問への答えではない決定を指している）"
            else:
                continue
            out.append((rec, at, f"質問を閉じた決定を確かめられません: {why}", fix, k["ref"]))
    return out


def changed_records(root, base):
    """PR で変えた記録のファイル（base がなければ空）"""
    if not base:
        return set()
    import refs
    return {p for p in refs.changed_files(root, base) if p.startswith(REVIEW + "/") and p.endswith(".tsv")
            and os.path.isfile(os.path.join(root, p))}


def own_record(root, kind, branch, base, touched):
    """この PR の記録。(パス, あるか)。パスは、ないときに作る所（ブランチが分からなければ None）"""
    k = KINDS[kind]
    if branch:
        p = own_path(kind, branch)
        if os.path.isfile(os.path.join(root, p)):
            return p, True
    legacy = os.path.isfile(os.path.join(root, k["legacy"]))
    if legacy and (not base or k["legacy"] in touched):  # LEGACY: 前の形のファイルにこの PR の点検を書いた
        return k["legacy"], True
    return (own_path(kind, branch) if branch else None), False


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
    branch = current_branch(root)
    touched = changed_records(root, base)
    near = None if in_pr or base else default_base(root)
    quiet = bool(near) and not design_changed(root, near)
    diff_hint = ("設計工程の出口の後に数行を直しただけなら、スキルの「差分の点検」で変えた行と影響の範囲だけを点検し、"
                 "stamp{opt} --diff origin/main で記録を付ける")
    for kind, k in KINDS.items():
        opt = " --kind 技術" if kind == "技術" else ""
        rec, exists = own_record(root, kind, branch, base, touched)
        mine = [p for p in records(root, kind) if p in touched and p != rec]
        fulls = [p for p in mine if is_full(p)]
        for p in fulls:  # この PR で足した全体の点検は、設計書全体の指紋で確かめる
            st = read_record(os.path.join(root, p))[0]
            if st is None or not fresh(root, design, st):
                problems.append((p, f"全体の{k['name']}の後に設計書が変わっています" if st else f"全体の{k['name']}に指紋がありません",
                                 "全体の点検の記録は、点検したときの設計書全体に対するものです",
                                 f"点検し直して python3 scripts/design/review_record.py stamp --full{opt} を実行してください", k["ref"]))
        covered = any(read_record(os.path.join(root, p))[0] and fresh(root, design, read_record(os.path.join(root, p))[0])
                      for p in fulls)
        st, rows = read_record(os.path.join(root, rec)) if exists else (None, [])
        where = rec or f"{k['dir']}/<ブランチ名>.tsv"
        if covered and not exists:
            pass  # この PR の全体の点検で足りる
        elif not exists and not in_pr and quiet:
            pass  # 手元で、向き先から設計書を変えていない（main の上など）
        elif st is None:
            problems.append((where, f"{k['name']}の記録がありません",
                             "人のレビューは、点検で見つかる問題を先につぶしてから始めます"
                             + ("（技術: 処理・データ・方式が業務の決定を満たし、本番で動き続けるか）" if kind == "技術" else ""),
                             f"点検役 {k['agent']}（スキル {k['skill']}）に頼む。点検役は begin{opt} で {where} を作り、結果の表を"
                             f"そこに保存して python3 scripts/design/review_record.py stamp{opt} を実行する。"
                             + diff_hint.format(opt=opt), k["ref"]))
        elif not fresh(root, design, st, base):
            span = ("この PR が変えた行と、その行が参照する・参照される行（影響の範囲）が、点検の後に変わっています"
                    "（ほかの PR を取り込んで範囲の行が変わったときも）" if st["form"] == "range"
                    else "記録は、点検したときの設計書に対するものです。直した後の設計書は点検されていません")
            problems.append((rec, f"{k['name']}の後に設計書が変わっています", span,
                             f"点検役 {k['agent']}（スキル {k['skill']}）で点検し直し、記録を書き直して stamp{opt} を実行してください"
                             "（前回の「扱い」は、同じ種別・根拠の行には引き継ぐ）。" + diff_hint.format(opt=opt), k["ref"]))
        checked = ([rec] if exists else []) + mine
        for p in checked:
            prow = rows if p == rec else read_record(os.path.join(root, p))[1]
            problems += closing_problems(root, design, k, p, prow, _before(root, base, p), base)
            problems += decision_problems(root, k, p, prow, _before(root, base, p))
            for r in open_rows(prow, k["blocking"]):
                kd = r["種別"]
                at = f"{r['根拠の行ID']}（{kd}）"
                if kd in k["blocking"]:
                    problems.append((p, f"{at} {r['指摘']}",
                                     f"「{kd}」は、残したまま実装に進むと手戻りになります",
                                     "設計書を直して点検し直すか（差分の点検で直ったと確かめたら「直した: コミット」）、"
                                     "直さないなら「扱い」の列に「受け入れる: 理由（決めた人・日付）」"
                                     "か「後で決める: #issue（関門: 設計工程の出口・実装の前・結合試験の前）」、"
                                     "仕組みの細部の話なら「実装へ: 行ID（テストの観点を書いた S-26 の行）」と書いてください", k["ref"]))
                else:
                    problems.append((p, f"{at} {r['指摘']}",
                                     "質問は業務で決めることです。人の答えを記録するか issue にしないと、決まるまで追えません",
                                     "人がその場で答えたら、案内役が決定の記録（docs/design/decisions.md）に行を足し、「扱い」の列に"
                                     "「決定: DR-xxxx」と書く。すぐ決まらないなら、スキルが出した下書きで issue を作り、"
                                     "「扱い」の列に「issue: #番号」と書いてください", k["ref"]))
        rest = [(p, len(open_rows(read_record(os.path.join(root, p))[1], k["blocking"])))
                for p in records(root, kind) if p not in checked]
        rest = [(p, n) for p, n in rest if n]
        if rest:
            print(f"WARN  [COMMON-011] ほかの{k['name']}の記録に、閉じていない止める指摘・質問が {sum(n for _, n in rest)} 件"
                  f"（{'、'.join(f'{p}（{n}）' for p, n in rest[:4])}{'…' if len(rest) > 4 else ''}）。"
                  "この PR では止めない。設計工程の出口までに閉じる", file=sys.stderr)
        if not in_pr and os.path.isfile(os.path.join(root, k["legacy"])):
            print(f"WARN  [COMMON-011] {k['legacy']} は前の形（1つのファイル）の記録です。"
                  "python3 scripts/design/review_record.py migrate で …/過去.tsv に移してください（読むのは今のまま）", file=sys.stderr)
    foundation = bool(re.search(r"^[ \t>]*設計の段階[:：][ \t]*土台", os.environ.get("TAZUNA_PR_BODY", ""), re.M))
    props = pending_proposals(design)
    if foundation and props:
        print(f"WARN  [COMMON-011] 土台の PR なので、業務の見出しの（案）{len(props)} 行は止めない（分担して仕上げるときに確かめる）", file=sys.stderr)
        props = []
    for lid, item, text in props:
        problems.append(("docs/design", f"{lid}（{item}）（案）{text}",
                         "「（案）」は AI が仮に置いた業務の判断で、まだ人が確かめていません。業務承認が要る見出しは、人が決めます",
                         "業務として正しければ「（案）」を外す。違えば書き直すか、決まっていなければ行を消して質問（issue）にする", REF))
    for rec, what, why, fix, ref in problems:
        if strict:
            print(f"ERROR [COMMON-011] {rec}\n  内容: {what}\n  理由: {why}\n  修正: {fix}\n  参照: {ref}", file=sys.stderr)
        else:
            print(f"WARN  [COMMON-011] {rec} : {what}（レビューを頼む前に直す）", file=sys.stderr)
    return 1 if strict and problems else 0


# ---------------------------------------------------------------- 移し替え

def migrate(root):
    """前の形（docs/review/設計書の点検.tsv・技術の点検.tsv）を …/過去.tsv に移す（git で追っていれば git mv）。
    中身（指紋・行・扱い）は変えない。止める指摘の扱いはそのまま"""
    moved = 0
    for kind, k in KINDS.items():
        src = os.path.join(root, k["legacy"])
        if not os.path.isfile(src):
            continue
        dst_rel = f"{k['dir']}/{PAST}.tsv"
        dst = os.path.join(root, dst_rel)
        if os.path.exists(dst):
            print(f"{dst_rel} がもうあります。{k['legacy']} は移しません（中身を見比べて、手で1つにしてください）")
            continue
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        tracked = _git(root, "ls-files", "--error-unmatch", k["legacy"]) is not None
        if not (tracked and _git(root, "mv", k["legacy"], dst_rel) is not None):
            os.rename(src, dst)
        print(f"{k['legacy']} → {dst_rel}")
        moved += 1
    if not moved:
        print("移す記録はありません（前の形のファイルがない）")
        return 0
    print("次の手順: 移したファイルだけをコミットし、PR を出す（設計書は変えないので COMMON-011 は止めない）。"
          "開いている設計の PR は、main を取り込んでから、次の点検で docs/review/<種類>/<ブランチ名>.tsv に記録を付ける")
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=["begin", "stamp", "check", "scope", "path", "migrate"])
    ap.add_argument("--base", help="比べる元（例 origin/main）。scope では必須。begin・stamp では範囲の指紋の比べる元（既定 DESIGN_BASE_REF か origin/main）")
    ap.add_argument("--diff", metavar="BASE", help="stamp: 差分の点検として、BASE からの変えた行を記録に残す（範囲の指紋の比べる元にもなる）")
    ap.add_argument("--kind", choices=list(KINDS), default="整合", help="記録の種類（整合: 設計書の点検、技術: 技術の点検）")
    ap.add_argument("--full", action="store_true", help="begin・stamp: 節目の全体の点検（docs/review/全体/日付_….tsv。設計書全体の指紋）")
    ap.add_argument("--branch", help="記録の名前にするブランチ（既定は今のブランチ）")
    ap.add_argument("--confirmed-by", metavar="名前", help="stamp: 点検役の代わりに、この人が差分を読んで確かめた（人が確かめた差分の行を残す）")
    ap.add_argument("--range", metavar="A..B", help="stamp --confirmed-by: 人が確かめた差分（省くと、前の点検の記録のコミットから HEAD まで）")
    ap.add_argument("--root", default=os.environ.get("TAZUNA_ROOT") or os.getcwd())
    a = ap.parse_args()
    if a.command == "migrate":
        return migrate(a.root)
    design = os.path.join(a.root, "docs", "design")
    if not os.path.isdir(design) or catalog.load(design) is None:
        return 0
    if a.command == "path":
        print(resolve(a.root, a.kind, a.branch, a.full, creating=True))
        return 0
    if a.command == "begin":
        return begin(a.root, design, a.kind, a.full, a.branch, a.base)
    if a.command == "scope":
        if not a.base:
            sys.exit("scope には --base（比べる元。例 origin/main）が要ります")
        return scope(a.root, design, a.base)
    if a.command == "stamp":
        return stamp(a.root, design, a.kind, a.diff, a.confirmed_by, a.range, a.full, a.branch, a.base)
    return check(a.root, design)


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
    テスト仕様に書き戻した行（扱い「書き戻した: 行ID」）は除く。転記がこの場面を、指す行の転記先に添える。
    記録はすべて（PR ごと・全体・過去・前の形）を読む。同じ場面が2つの記録にあれば1つにする"""
    out = {}
    for kind in KINDS:
        for r in all_rows(root, kind):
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
            if ids and note not in out.get(ids[0], []):
                out.setdefault(ids[0], []).append(note)
    return out


if __name__ == "__main__":
    sys.exit(main())
