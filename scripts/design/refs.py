#!/usr/bin/env python3
"""設計書の行どうしの参照（下流の行 → 上流の行）を読み、逆引きする。

  python3 scripts/design/refs.py to S-22-012/D-04004/7        # この行を指している行（見出しや DR 番号でもよい）と、コードで指している所
  python3 scripts/design/refs.py from S-26-015/D-15001/20     # この行が指している行
  python3 scripts/design/refs.py changed --base origin/main   # PR で変えた・廃止した行と、それを指している行（同じ PR で変えたか）とコード
  python3 scripts/design/refs.py export [--out refs.json]     # すべての参照を JSON で書き出す（--out がなければ画面に出す）
  to・changed に --code を付けると、コードで指している所を1か所ずつ（ファイル:行）出す（付けなければ件数とファイル名だけ）

決まりを変えたとき、同じ決まりから出た別の書類の行を直し漏れないために使う（tour-reservation #198 で、
M-00014 の送る時の決まり S-22-012/D-04004/7 を直したとき、それを指す5行のうち3行が残った）。
言葉の検索（grep -rn）と一緒に使う。参照を書かずに同じ決まりを別の言葉で書いた行は、ここでは出ない。

読むもの（どれも読むだけ）:
- 設計書（docs/design/S-*.md）の行「- [n] 本文」と、行の下に字下げして書いた添付
- 画面モック（docs/design/mock/*.html）のコメント「<!-- … -->」
- 決定の記録（docs/design/decisions.md）の行。DR 番号が指す先にもなる
- 上流の変更の提案（docs/proposals/*.md）の行
- テストの @Tag・本体コードと DDL のコメント（読む所と形は scripts/design/code_refs.py。設計書の行とは分けて、後に出す）
廃止した行（「- [n] （廃止…」）は、指す側としては数えない（指される側としては「廃止」と出す）。
コードは1段だけ引く（コードを指している行は辿らない）。何段も辿ると広がりすぎるので、影響がある行だけ人が次の行へ進む。

参照の書き方（読む形）:
- 別の書類の行: S-22-012/D-04004/7。続けて「・/8」「・D-04005/2」（前と同じ書類）、範囲「/13〜/16」、
  書類の範囲「S-25-002〜004/D-13001/2」。「、D-04005/2」は本文のある書類の行と読む
- 書類の番号を省いた形: S-20/D-05014/2（その書類の種類の書類が1つだけのとき、その書類と読む）
- 同じ書類の行: D-04004/7（範囲・続けも同じ）、「D-04001 の [1] → [3]」
- 同じ見出しの行: [6]・[10]〜[14]（設計書の行の本文だけ。添付・モック・記録・提案では読まない）
- 見出しごと: S-17-001/D-04010（行の番号がないもの）。「S-13-001/D-10001 の [35]」は行
- 人の決定の記録: DR-0017
- 参照のある文のまとまりに「廃止」「から移した」「置き換え」などがある参照（「S-19-001/D-16009/5 から移した」）と、
  廃止した行が置き換え先として指している行からの参照は、前の行に触れているだけとして読む（history）
モックとプロポーザルの「D-02011/3」のような書類のない参照は、同じコメントの前の参照の書類と読む。
モックでは、それもなければ画面の ID（SC-06）が名前に入った設計書と読む。

書き出し（export）の形（schema: "tazuna-refs/1"）:
  {
    "schema": "tazuna-refs/1",
    "root": "リポジトリのルート（絶対パス）", "commit": "HEAD のコミット（git でなければ null）",
    "nodes": [ {"id": "S-22-012/D-04004/7", "kind": "line", "file": "docs/design/S-22-012_….md", "line": 112,
                "doc": "S-22-012", "item": "D-04004", "abolished": false, "text": "本文"},
               {"id": "S-22-012/D-04004", "kind": "heading", "file": …, "line": 104, "doc": …, "item": …, "text": "見出しの名前"},
               {"id": "DR-0017", "kind": "dr", "file": "docs/design/decisions.md", "line": 12, "text": "決めたこと", "replaced_by": null},
               {"id": "docs/design/mock/SC-06.html:12", "kind": "place", "file": …, "line": 12, "text": "コメントの本文"} ],
    "edges": [ {"from": "S-26-015/D-15001/20", "to": "S-22-012/D-04004/7", "kind": "line",
                "form": "full", "state": "live", "inner": false, "history": false,
                "file": "docs/design/S-26-015_….md", "line": 29} ]
  }
  nodes の line（kind=line）で廃止した行は、置き換え先の行を "successors" に持つ
  kind（edges）: line（行を指す）・heading（見出しごと指す）・dr（決定の記録の番号を指す）
  form: full（S-xx-xxx/D-xxxxx/n）・chain（続け「・/8」「・D-xxxxx/n」と範囲の2つ目から）・doctype（S-20/D-…/n）・
        item（D-xxxxx/n）・local（D-xxxxx の [n]）・bracket（[n]）・heading・dr
  state: live（ある）・abolished（廃止した行）・missing（ない）・ambiguous（S-21/D-02018 のように、書類の種類だけで
         その種類の書類が2つ以上ある）・replaced（置き換えられた DR）
  inner: 範囲（/13〜/16）の中ほどの番号（/14・/15）
  history: 前の行に触れているだけの参照（参照のある文のまとまりに「廃止」「から移した」「置き換え」「の参照を」
           「作ったとき」「直したとき」「を足したもの」などがある。または、廃止した行が置き換え先としてこの行を指している）
  from の行が廃止した行のとき、その参照は edges に入れない（指す側として数えないため）。
  コード側（#63 で足した欄。版は上げない。読む側は知らない欄を無視する）:
    "code_files": {"test": ["src/test/**/*.java"], "main": ["src/main/**"], "ddl": ["db/**/*.sql"]}  読んだファイルの形
    "code_refs": [ {"to": "S-22-012/D-04004/7", "kind": "line", "side": "test", "form": "tag",
                    "file": "src/test/java/…Test.java", "line": 12, "state": "live"} ]
    kind: line（行）・heading（見出しまで。S-26-002/D-15008）。side: test（@Tag）・main（本体コードのコメント）・ddl（DDL のコメント）
    form: tag（@Tag の値）・comment（コメントの中）。state: live・abolished・missing（edges と同じ）
外の道具（himotoki など）はこのファイルを読むだけにする。tazuna の Lint（COMMON-022）は外の道具に頼らない。
"""
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import catalog  # noqa: E402
import code_refs  # noqa: E402
import decisions  # noqa: E402

SCHEMA = "tazuna-refs/1"
NUM = r"(\d+)(?:\s*[〜～]\s*/?(\d+))?"
NOT_BEFORE = r"(?<![A-Za-z0-9_/-])"  # 日本語の文字のすぐ後の参照も読む（\w は日本語の文字を含むので使わない）
FULL = re.compile(NOT_BEFORE + r"(S-\d{2}(?:-\d{3})?)(?:[〜～](\d{3}))?/(D-\d{5})(?!\d)")
SLASH_NUM = re.compile(r"/" + NUM + r"(?![\d/])")
CONT_NUM = re.compile(r"\s*[・、,]\s*/" + NUM + r"(?![\d/])")
# 「・D-04005/2」は前の参照と同じ書類。「、D-04005/2」は本文のある書類（パイロットの書き方）
CONT_ITEM = re.compile(r"\s*・\s*(D-\d{5})(?!\d)(?:/" + NUM + r"(?![\d/]))?")
BRACKETS = r"((?:\[\d+\](?:\s*(?:→|〜|～|、|,|・|と|から)\s*)?)+)"
NO_BRACKETS = re.compile(r"\s*の\s*" + BRACKETS)
LOCAL = re.compile(NOT_BEFORE + r"(D-\d{5})\s*の\s*" + BRACKETS)
BARE_ITEM = re.compile(NOT_BEFORE + r"(D-\d{5})/" + NUM + r"(?![\d/])")
BRACKET = re.compile(r"(?<![!A-Za-z0-9_])\[(\d+)\](?:\s*[〜～]\s*\[(\d+)\])?(?!\()")
DR_RE = re.compile(r"(?<![A-Za-z0-9_-])DR-\d{4}(?!\d)")
COMMENT = re.compile(r"<!--(.*?)-->", re.S)
MAX_RANGE = 60  # これより広い範囲は書き間違いとして、はじめの番号だけを読む
# 参照のある文のまとまり（「。」と括弧で区切る）にこれがあれば、前の行に触れているだけ（移した元・置き換えた元・作ったときの記録）
HISTORY = re.compile(r"廃止|から移した|置き換え|の参照を|作ったとき|直したとき|を足したもの|を足して")


def _nums(a, b):
    """番号の並び。(番号, 範囲の中ほどか)"""
    a = int(a)
    if b and a <= int(b) <= a + MAX_RANGE:
        b = int(b)
        return [(str(i), a < i < b) for i in range(a, b + 1)]
    return [(str(a), False)]


def _brackets(s):
    out = []
    for m in BRACKET.finditer(s):
        out += _nums(m.group(1), m.group(2))
    return out


def _segment(text, s, e):
    """参照を含む文のまとまり。括弧の中なら、いちばん内側の括弧の中。括弧の外なら「。」と改行で区切った文"""
    depth, start = 0, None
    for i in range(s - 1, -1, -1):  # 内側の開き括弧を探す
        c = text[i]
        if c == "）":
            depth += 1
        elif c == "（":
            if depth == 0:
                start = i + 1
                break
            depth -= 1
    if start is not None:
        depth, end = 0, len(text)
        for i in range(e, len(text)):
            c = text[i]
            if c == "（":
                depth += 1
            elif c == "）":
                if depth == 0:
                    end = i
                    break
                depth -= 1
        seg = text[start:end]
        k = s - start
        a = max(seg.rfind("。", 0, k), -1)
        b = seg.find("。", k)
        return seg[a + 1:b if b >= 0 else len(seg)]
    a = max(text.rfind("。", 0, s), text.rfind("\n", 0, s))
    ends = [i for i in (text.find("。", e), text.find("\n", e)) if i >= 0]
    return text[a + 1:min(ends) if ends else len(text)]


def parse(text, inst=None, here=None, brackets=False):
    """本文の中の参照。[{doc, item, num（見出しごとなら None）, kind, form, inner, history, start, end}]
    doc は書類実体（S-22-012）か、番号を省いた書類の種類（S-20）か、None（同じ書類が分からない）。
    inst は本文のある書類実体、here は本文のある見出しの項番。brackets を付けると「[n]」を同じ見出しの行として読む。
    inner は範囲（/13〜/16）の中ほどの番号。history は前の行に触れているだけの参照（HISTORY）"""
    refs, buf = [], list(text)

    def add(docs, item, nums, form, s, e):
        for doc in docs:
            if not nums:
                refs.append({"doc": doc, "item": item, "num": None, "kind": "heading", "form": "heading", "inner": False,
                             "start": s, "end": e})
            for i, (n, inner) in enumerate(nums):
                refs.append({"doc": doc, "item": item, "num": n, "kind": "line", "inner": inner,
                             "form": form if i == 0 else "chain", "start": s, "end": e})

    def mask(s, e):
        buf[s:e] = " " * (e - s)

    def chain(docs, item, p):
        """「・/8」「・D-04005/2」「〜/16」の続き。読んだところの終わりを返す"""
        while True:
            c = CONT_NUM.match(text, p)
            if c:
                add(docs, item, _nums(c.group(1), c.group(2)), "chain", c.start(), c.end())
                p = c.end()
                continue
            c = CONT_ITEM.match(text, p)
            if c and docs != [None]:
                item = c.group(1)
                add(docs, item, _nums(c.group(2), c.group(3)) if c.group(2) else [], "chain", c.start(), c.end())
                p = c.end()
                continue
            return p

    last = None
    for m in FULL.finditer(text):
        if buf[m.start()] == " ":
            continue
        doc, upto, item, p = m.group(1), m.group(2), m.group(3), m.end()
        docs = [doc]
        if upto and len(doc) > 4 and int(doc[5:]) < int(upto) <= int(doc[5:]) + MAX_RANGE:  # S-25-002〜004/D-13001/2
            docs = [f"{doc[:4]}-{i:03d}" for i in range(int(doc[5:]), int(upto) + 1)]
        form = "full" if len(doc) > 4 else "doctype"
        s = SLASH_NUM.match(text, p)
        if s:
            add(docs, item, _nums(s.group(1), s.group(2)), form, m.start(), s.end())
            p = chain(docs, item, s.end())
        else:
            b = NO_BRACKETS.match(text, p)
            if b:
                add(docs, item, _brackets(b.group(1)), form, m.start(), b.end())
                p = b.end()
            else:
                add(docs, item, [], "heading", m.start(), p)
                p = chain(docs, item, p)
        mask(m.start(), p)
        last = docs
    masked = "".join(buf)
    for m in LOCAL.finditer(masked):
        add([inst], m.group(1), _brackets(m.group(2)), "local", m.start(), m.end())
        mask(m.start(), m.end())
    masked = "".join(buf)
    for m in BARE_ITEM.finditer(masked):
        docs = [inst] if inst else (last or [None])
        n0 = len(refs)
        add(docs, m.group(1), _nums(m.group(2), m.group(3)), "item", m.start(), m.end())
        p = chain(docs, m.group(1), m.end())
        if docs == [None]:  # どの書類か分からない参照は読まない
            del refs[n0:]
        mask(m.start(), p)
    masked = "".join(buf)
    for m in DR_RE.finditer(masked):
        refs.append({"doc": None, "item": None, "num": None, "dr": m.group(0), "kind": "dr", "form": "dr", "inner": False,
                     "start": m.start(), "end": m.end()})
        mask(m.start(), m.end())
    if brackets and inst and here:
        masked = "".join(buf)
        for m in BRACKET.finditer(masked):
            add([inst], here, _nums(m.group(1), m.group(2)), "bracket", m.start(), m.end())
    for r in refs:
        r["history"] = bool(HISTORY.search(_segment(text, r["start"], r["end"])))
    return refs


def abolished(text):
    """廃止した行の本文（「（廃止）理由」「（廃止。[3]で置き換え）」）"""
    return text.lstrip().startswith("（廃止")


SUCCESSOR = re.compile(r"^\s*（廃止[^）]*）(?:\s*→\s*[^。（]*)?")


def successor_part(text):
    """廃止した行の本文のうち、置き換え先を書いたところ（「（廃止。[3]で置き換え）」「（廃止）→ S-09-001/D-19003/1 に移した」）"""
    m = SUCCESSOR.match(text)
    return m.group(0) if m else ""


def norm(text):
    """中身の比べ方。人の決定の印と、行の頭の（案）・（実装）は比べない（印を付けただけの行は、決まりを変えていない）"""
    t = decisions.DECIDED.sub("", text)
    for mark in (catalog.PROPOSAL, catalog.IMPLEMENTED):
        if t.startswith(mark):
            t = t[len(mark):]
    return re.sub(r"\s+", "", t)


class Graph:
    """参照の網。nodes {id: 辞書}、edges [辞書]"""

    def __init__(self, root, code=True):
        """code を外すと、コード側（テスト・本体・DDL）を読まない（設計書だけの Lint COMMON-022 用）"""
        self.root = root
        self.nodes, self.edges, self.code = {}, [], []
        design = os.path.join(root, "docs", "design")
        self.files = catalog.design_files(design)
        self.types = {}
        for inst in self.files:
            self.types.setdefault(inst[:4], []).append(inst)
        self.texts = {}  # 書類実体 → 本文
        for inst, name in sorted(self.files.items()):
            text = open(os.path.join(design, name), encoding="utf-8").read()
            self.texts[inst] = text
            self._design(inst, f"docs/design/{name}", text)
        self._mocks(os.path.join(design, "mock"))
        self._record()
        self._proposals(os.path.join(root, "docs", "proposals"))
        for e in self.edges:
            e["state"] = self.state(e["to"], e["kind"])
            if e["state"] == "abolished" and e["from"] in self.nodes[e["to"]].get("successors", ()):
                e["history"] = True  # 廃止した行が「この行で置き換えた」と指している行（置き換え先が元の行に触れている）
        if code:
            self.code = code_refs.scan(root, parse)
            for c in self.code:
                c["state"] = self.state(c["to"], c["kind"])

    # ---------------------------------------------------------------- 読む

    def _design(self, inst, rel, text):
        heads, lines, _, attach, _ = catalog.scan_design(text)
        for n, iid, label in heads:
            if iid:
                self.nodes[f"{inst}/{iid}"] = {"id": f"{inst}/{iid}", "kind": "heading", "file": rel, "line": n,
                                               "doc": inst, "item": iid, "text": label}
        for n, num, body, under in lines:
            if num is None or under in (None, "?"):
                continue
            lid = catalog.line_id(inst, under, num)
            ab = abolished(body)
            self.nodes[lid] = {"id": lid, "kind": "line", "file": rel, "line": n, "doc": inst, "item": under,
                               "abolished": ab, "text": body}
            if ab:  # 廃止した行は指す側に数えない。置き換え先（「（廃止。[3]で置き換え）」「→ S-09-001/D-19003/1」）だけ控える
                self.nodes[lid]["successors"] = sorted({self._target(r) for r in parse(successor_part(body), inst, under, brackets=True)
                                                        if r["kind"] == "line"})
                continue
            refs = parse(body, inst, under, brackets=True)
            if n in attach:
                refs += parse(attach[n], inst, under)
            self._add(lid, refs, rel, n)

    def _mocks(self, folder):
        if not os.path.isdir(folder):
            return
        for name in sorted(os.listdir(folder)):
            if not name.endswith(".html"):
                continue
            rel = f"docs/design/mock/{name}"
            stem = name[:-5]
            own = [i for i, f in self.files.items() if re.match(r"S-\d{2}-\d{3}_" + re.escape(stem) + r"(?!\d)", f)]
            text = open(os.path.join(folder, name), encoding="utf-8").read()
            for m in COMMENT.finditer(text):
                n = text.count("\n", 0, m.start()) + 1
                pid = f"{rel}:{n}"
                body = m.group(1).strip()
                refs = parse(body, own[0] if len(own) == 1 else None)
                if refs:
                    self.nodes[pid] = {"id": pid, "kind": "place", "file": rel, "line": n, "text": body}
                    self._add(pid, refs, rel, n)

    def _record(self):
        rows, _, exists = decisions.load_record(self.root)
        if not exists:
            return
        rel = decisions.RECORD.replace(os.sep, "/")
        gone = decisions.replaced(rows)
        for rid, r in rows.items():
            self.nodes[rid] = {"id": rid, "kind": "dr", "file": rel, "line": r["line"], "text": r["what"],
                               "replaced_by": gone.get(rid)}
            self._add(rid, [x for x in parse(r["what"] + " " + r["basis"]) if x.get("dr") != rid], rel, r["line"])

    def _proposals(self, folder):
        if not os.path.isdir(folder):
            return
        for name in sorted(os.listdir(folder)):
            if not name.endswith(".md"):
                continue
            rel = f"docs/proposals/{name}"
            for n, raw in enumerate(open(os.path.join(folder, name), encoding="utf-8").read().splitlines(), 1):
                refs = parse(raw)
                if refs:
                    pid = f"{rel}:{n}"
                    self.nodes[pid] = {"id": pid, "kind": "place", "file": rel, "line": n, "text": raw.strip()}
                    self._add(pid, refs, rel, n)

    def resolve(self, doc):
        """書類の種類だけの参照（S-20）を書類実体にする。1つに決まらなければそのまま"""
        if doc and len(doc) == 4 and len(self.types.get(doc, [])) == 1:
            return self.types[doc][0]
        return doc

    def _target(self, r):
        if r["kind"] == "dr":
            return r["dr"]
        return f"{self.resolve(r['doc'])}/{r['item']}" + (f"/{r['num']}" if r["num"] else "")

    def _add(self, frm, refs, rel, n):
        seen = set()
        for r in refs:
            to = self._target(r)
            if to == frm or (to, r["kind"]) in seen:
                continue
            seen.add((to, r["kind"]))
            self.edges.append({"from": frm, "to": to, "kind": r["kind"], "form": r["form"], "inner": r["inner"],
                               "history": r["history"], "file": rel, "line": n})

    def state(self, to, kind):
        node = self.nodes.get(to)
        if node is None:
            doc = to.split("/")[0]
            return "ambiguous" if len(doc) == 4 and len(self.types.get(doc, [])) > 1 else "missing"
        if kind == "line" and node.get("abolished"):
            return "abolished"
        if kind == "dr" and node.get("replaced_by"):
            return "replaced"
        return "live"

    # ---------------------------------------------------------------- 引く

    def to(self, target):
        """target を指している参照。行なら、その見出しごと指す参照も（kind=heading）"""
        out = [e for e in self.edges if e["to"] == target]
        parts = target.split("/")
        if len(parts) == 3:
            head = "/".join(parts[:2])
            out += [e for e in self.edges if e["to"] == head]
        elif len(parts) == 2:
            out += [e for e in self.edges if e["to"].startswith(target + "/")]
        return out

    def frm(self, source):
        return [e for e in self.edges if e["from"] == source]

    def code_to(self, target):
        """target をコードで指している所。(行の参照, 見出しまでの参照)。
        行なら、その行を指すものと、その見出しまでを指すもの。見出しなら、その下の行を指すものと、見出しまでを指すもの"""
        parts = target.split("/")
        if len(parts) == 3:
            head = "/".join(parts[:2])
            return ([c for c in self.code if c["kind"] == "line" and c["to"] == target],
                    [c for c in self.code if c["kind"] == "heading" and c["to"] == head])
        if len(parts) == 2:
            return ([c for c in self.code if c["kind"] == "line" and c["to"].startswith(target + "/")],
                    [c for c in self.code if c["kind"] == "heading" and c["to"] == target])
        return [], []

    def export(self):
        return {"schema": SCHEMA, "root": os.path.abspath(self.root), "commit": head_commit(self.root),
                "nodes": list(self.nodes.values()), "edges": self.edges,
                "code_files": code_refs.patterns(), "code_refs": self.code}


# ---------------------------------------------------------------- git と比べる

def git(root, *args):
    return subprocess.run(["git", "-C", root, "-c", "core.quotepath=off", *args], capture_output=True, text=True)


def head_commit(root):
    r = git(root, "rev-parse", "HEAD")
    return r.stdout.strip() if r.returncode == 0 else None


def merge_base(root, base):
    mb = git(root, "merge-base", "HEAD", base)
    return mb.stdout.strip() if mb.returncode == 0 and mb.stdout.strip() else base


def changed_files(root, base):
    """base（分かれ目に直す）から変えたファイル（まだコミットしていないものと、git に入れていない新しいファイルも）"""
    base = merge_base(root, base)
    r = git(root, "diff", "--name-only", base)
    out = set(r.stdout.splitlines()) if r.returncode == 0 else set()
    r = git(root, "ls-files", "--others", "--exclude-standard")
    if r.returncode == 0:
        out |= set(r.stdout.splitlines())
    return out


def old_text(root, base, rel):
    r = git(root, "show", f"{base}:{rel}")
    return r.stdout if r.returncode == 0 else None


def changes(root, graph, base):
    """base（分かれ目に直す）と比べた、行と場所の変わり方。
    {id: 状態}。状態は 足した・変えた・廃止した・印を変えた（人の決定の印や行の頭の（案）だけを変えた）・消した。場所（モック・提案）は 足した・変えた。
    置き換えられた DR（この PR で置き換える行を足した）は 置き換えた"""
    base = merge_base(root, base)
    out = {}
    for inst, name in sorted(graph.files.items()):
        rel = f"docs/design/{name}"
        old = old_text(root, base, rel)
        before = {}
        if old is not None:
            _, lines, _ = catalog.parse_design(old)
            before = {catalog.line_id(inst, u, n): t for _, n, t, u in lines if n is not None and u}
        now = {nid: nd for nid, nd in graph.nodes.items() if nd["kind"] == "line" and nd["doc"] == inst}
        for lid, nd in now.items():
            if lid not in before:
                out[lid] = "足した"
            elif before[lid] != nd["text"]:
                if nd["abolished"] and not abolished(before[lid]):
                    out[lid] = "廃止した"
                elif norm(before[lid]) == norm(nd["text"]):
                    out[lid] = "印を変えた"
                else:
                    out[lid] = "変えた"
        for lid in before.keys() - now.keys():
            out[lid] = "消した"
    olds = {}
    for nid, nd in graph.nodes.items():
        if nd["kind"] != "place":
            continue
        if nd["file"] not in olds:
            olds[nd["file"]] = old_text(root, base, nd["file"])
        old = olds[nd["file"]]
        if old is None:
            out[nid] = "足した"
        elif nd["text"] not in old:
            out[nid] = "変えた"
    rec = old_text(root, base, decisions.RECORD.replace(os.sep, "/"))
    old_ids = {r["id"] for r in decisions.read_record(rec)[0]} if rec else set()
    for nid, nd in graph.nodes.items():
        if nd["kind"] == "dr" and nd.get("replaced_by") and nd["replaced_by"] not in old_ids:
            out[nid] = "置き換えた"
    return out


ORIGIN = ("変えた", "印を変えた", "廃止した", "消した", "置き換えた")  # 印の範囲を変えたときも、同じ決定を写した行の印を揃える（#198）


def citers_of_changes(graph, ch):
    """変えた・廃止した行（と置き換えた DR）ごとに、それを指している生きている行と場所。
    [(元, 状態, [(参照, 指す側の状態 or None)])]。見出しごとの参照と、提案・決定の記録からの参照は入れない"""
    out = []
    for oid in sorted(i for i, s in ch.items() if s in ORIGIN):
        rows = []
        for e in graph.edges:
            if e["to"] != oid or e["kind"] not in ("line", "dr"):
                continue
            src = graph.nodes.get(e["from"], {})
            if src.get("kind") == "dr" or src.get("file", "").startswith("docs/proposals/"):
                continue
            rows.append((e, ch.get(e["from"])))
        out.append((oid, ch[oid], rows))
    return out


# ---------------------------------------------------------------- 画面

def show(graph, e, side):
    nid = e[side]
    nd = graph.nodes.get(nid, {})
    where = f"{nd['file']}:{nd['line']}" if nd else "（ない）"
    text = (nd.get("text") or "").replace("\n", " ")
    tag = {"heading": "（見出しごと）", "dr": ""}.get(e["kind"], "")
    st = {"abolished": "【廃止した行】", "missing": "【ない】", "replaced": "【置き換えられた】"}.get(e["state"], "") if side == "to" else ""
    return f"- {nid}{tag}{st}  {where}  {text[:140]}"


CODE_STATE = {"abolished": "【廃止した行】", "missing": "【ない】"}


def _files(rows, mine=()):
    """「a.java（2 か所）、b.java（この PR で変えた）」の形。mine は PR で変えたファイル"""
    count = {}
    for c in rows:
        count[c["file"]] = count.get(c["file"], 0) + 1
    out = []
    for f, n in sorted(count.items()):
        notes = ([f"{n} か所"] if n > 1 else []) + (["この PR で変えた"] if f in mine else [])
        out.append(f + (f"（{'・'.join(notes)}）" if notes else ""))
    return "、".join(out)


def code_lines(rows, detail, mine=(), indent=""):
    """コードで指している所を、側（テスト・本体・DDL）ごとに。detail なら1か所ずつ"""
    out = []
    for side in code_refs.SIDES:
        mine_rows = [c for c in rows if c["side"] == side]
        if not mine_rows:
            continue
        nf = len({c["file"] for c in mine_rows})
        out.append(f"{indent}- {code_refs.LABEL[side]}: {nf} ファイル  {_files(mine_rows, mine)}")
        if detail:
            for c in sorted(mine_rows, key=lambda c: (c["file"], c["line"])):
                out.append(f"{indent}  - {c['file']}:{c['line']}  {c['to']}{CODE_STATE.get(c['state'], '')}")
    return out


def code_note(graph, nid):
    """指している行を、さらにコードで指している数（数だけ。辿るのはその行を to で引いたとき）"""
    lines, _ = graph.code_to(nid) if nid.count("/") == 2 else ([], [])
    if not lines:
        return ""
    count = {}
    for c in lines:
        count.setdefault(c["side"], set()).add(c["file"])
    return "  ［この行を指すコード: " + "・".join(f"{code_refs.LABEL[s]} {len(count[s])}" for s in code_refs.SIDES if s in count) + " ファイル］"


def show_code(graph, target, detail):
    if not target.startswith("S-") or target.count("/") not in (1, 2):
        return []  # DR 番号・モックや提案の場所はコードから指さない
    lines, heads = graph.code_to(target)
    nf = len({c["file"] for c in lines + heads})
    out = [f"コードで指している所（1段。テスト・本体・DDL）: {nf} ファイル（行の参照 {len(lines)} か所・見出しまで {len(heads)} か所）"]
    out += code_lines(lines, detail)
    if heads:
        out.append(f"見出しまでの参照（{'・'.join(sorted({c['to'] for c in heads}))}。行は決まらないので、中身を読んで確かめる）:")
        out += code_lines(heads, detail, indent="  ")
    if (lines or heads) and not detail:
        out.append("（1か所ずつは --code を付ける）")
    return out


def changed_code(graph, items, root, base, detail):
    """changed のコードの部分。変えた・廃止した行ごとに、コードで指している所（PR で変えたファイルか）"""
    mine = changed_files(root, base)
    out, heads, files, done = ["", "## コードで指している所（1段。テスト・本体・DDL。実装で直すかを確かめる）", ""], {}, set(), set()
    for oid, st, _ in items:
        lines, hs = graph.code_to(oid)
        for c in hs:
            heads.setdefault(c["to"], []).append(c)
        if lines:
            out.append(f"### {oid}（{st}）")
            out += code_lines(lines, detail, mine) + [""]
            files |= {c["file"] for c in lines}
    for h, rows in sorted(heads.items()):
        uniq = {(c["file"], c["line"]): c for c in rows}.values()
        out.append(f"### {h}（見出しまでの参照。この見出しの行を変えた）")
        out += code_lines(list(uniq), detail, mine) + [""]
        files |= {c["file"] for c in uniq}
    if not files:
        out.append("コードで指している所はありません（行 ID を書いていないコードは出ない。言葉の検索でも探す）")
        return out
    touched = len(files & mine)
    out.append(f"コードで指している所: {len(files)} ファイル（この PR で変えたもの {touched}）。"
               "設計の PR では直さなくてよい。実装で直すものの一覧にする（1か所ずつは --code）")
    return out


def main(argv):
    root = os.environ.get("TAZUNA_ROOT") or os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__.strip())
        return 0 if argv else 2
    cmd, rest = argv[0], argv[1:]
    detail = "--code" in rest
    rest = [a for a in rest if a != "--code"]
    graph = Graph(root, code=cmd in ("to", "changed", "export"))
    if cmd in ("to", "from") and rest:
        for target in rest:
            rows = graph.to(target) if cmd == "to" else graph.frm(target)
            nd = graph.nodes.get(target)
            print(f"# {target}" + ("（ない）" if nd is None else f"  {nd['file']}:{nd['line']}" + ("【廃止した行】" if nd.get("abolished") else "")))
            if cmd == "to":
                print(f"指している行: {len(rows)} 件")
                for e in sorted(rows, key=lambda e: (e["kind"] == "heading", e["from"])):
                    print(show(graph, e, "from") + code_note(graph, e["from"]))
                for row in show_code(graph, target, detail):
                    print(row)
            else:
                print(f"指している先: {len(rows)} 件")
                for e in rows:
                    print(show(graph, e, "to"))
        return 0
    if cmd == "changed":
        base = rest[rest.index("--base") + 1] if "--base" in rest else os.environ.get("DESIGN_BASE_REF") or "origin/main"
        ch = changes(root, graph, base)
        items = citers_of_changes(graph, ch)
        print(f"# 変えた・廃止した行と、それを指している行（{base} から）\n")
        if not items:
            print("変えた・廃止した行はありません（足しただけの行は出しません）")
            return 0
        left, quiet = 0, []
        for oid, st, rows in items:
            if not rows:
                quiet.append(f"{oid}（{st}）")
                continue
            print(f"## {oid}（{st}）")
            for e, cst in sorted(rows, key=lambda x: x[0]["from"]):
                mark = f"この PR で{cst}" if cst else "変えていない"
                left += 0 if cst else 1
                print(show(graph, e, "from") + f"  ← {mark}")
            print()
        if quiet:
            print(f"指している行がない、変えた・廃止した行（{len(quiet)} 件。言葉の検索でも探す）: " + "、".join(quiet) + "\n")
        print(f"変えていない、指している行: {left} 件。1件ずつ読み、直すか、直さなくてよい理由を PR に書く")
        print("\n".join(changed_code(graph, items, root, base, detail)))
        return 0
    if cmd == "export":
        data = json.dumps(graph.export(), ensure_ascii=False, indent=1)
        if "--out" in rest:
            out = rest[rest.index("--out") + 1]
            with open(out, "w", encoding="utf-8") as fp:
                fp.write(data + "\n")
            print(f"{out} に書き出しました（行 {sum(1 for n in graph.nodes.values() if n['kind'] == 'line')}・参照 {len(graph.edges)}）")
        else:
            print(data)
        return 0
    print(__doc__.strip())
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
