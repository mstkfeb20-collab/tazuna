"""行 ID の参照の読み方と、テストコード・本体コード・DDL に書いた参照を読む所（読むだけ）。
決まり（書く形・使わない形・参照ではないもの）は harness/line-refs.md。その表の例は scripts/lint/tests/test-ref-grammar.sh が
この部品に流して確かめる（文書と部品がずれたらテストが落ちる）。

使う所: refs.py（逆引き）・report.py（@Tag を数える）・Lint COMMON-022（行の参照）・023（@Tag）・024（決まりの形か）。
読み方を別に持たない。

  parse(本文, …)   設計書・モック・決定の記録・提案の本文の参照を読む。書く形より少し広く読む
                   （古い書き方「S-20/D-…」「・」の代わりの「、」なども、黙って落とさないため）。広く読んだ分は check が出す
  check(本文, 場所) 参照のように見えて、書く形になっていないもの（読まないもの・広く読んでいるだけのもの）
  scan(ルート)     コード側の参照

コードの読む所（どれも空白で区切ったファイルの形。環境変数で変えられる）:
  テスト  TAZUNA_REF_TESTS（既定 "src/test/**/*.java"）  @Tag("…") の値だけ
  本体    TAZUNA_REF_MAIN （既定 "src/main/**"）           コメントの中だけ
  DDL     TAZUNA_REF_DDL  （既定 "db/**/*.sql"）           コメントと文字列（COMMENT ON の説明）の中だけ
同じファイルが2つに当てはまるときは、テスト・DDL・本体の順で先のものにする。
コードで読む形: @Tag は値の全体が「S-xx-xxx/D-xxxxx/n」（行）か「S-xx-xxx/D-xxxxx」（見出しまで）のものだけ。
コメントは書類の番号から書いた参照と、そのすぐ後の続け・範囲だけ（書類の番号のない「D-xxxxx/n」「[n]」は、どの書類か決まらないので読まない）。
コメントの見分け方: .java などは「//」「/* */」（文字列の中は除く）、.sql は「--」「/* */」と '…'、
.html・.xml は「<!-- -->」、.yml・.properties などは「#」。それ以外の拡張子はファイル全体を読む。
"""
import glob
import os
import re

GRAMMAR_DOC = "harness/line-refs.md"

# ================================================================ 読む（parse）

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


# ================================================================ 決まりの形か（check）

# 書く形（harness/line-refs.md の「書く形」）。parse はこれより広く読む
W_NUM = r"/\d+(?:[〜～]/?\d+)?(?![\d/])"
W_HEAD = re.compile(NOT_BEFORE + r"S-\d{2}-\d{3}(?:[〜～]\d{3})?/D-\d{5}(?!\d)")
W_SLASH_NUM = re.compile(W_NUM)
W_CONT = re.compile(r"・(?:/\d+(?:[〜～]/?\d+)?|D-\d{5}(?!\d)(?:" + W_NUM + r")?)(?![\d/])")
W_ITEM = re.compile(NOT_BEFORE + r"D-\d{5}" + W_NUM)
W_LOCAL = re.compile(r"\s*の\s*" + BRACKETS)
END = r"(?=[）)\]」、。・,\s]|$)"  # 書き間違いと見るのは、番号のすぐ後が区切りのとき（「・3日前」は続けの書き間違いにしない）
# 書く形の参照のすぐ後に続いていたら、続け・範囲の書き間違い（読まないか、読むが書く形でない）。(式, いけないこと, 正しい印)
AFTER = [
    (re.compile(r"(?:\s+・\s*|・\s+)(?:/\d+|D-\d{5}(?:/\d+)?)"), "続けの「・」の前後に空白があります", "・"),
    (re.compile(r"\s*[、,，]\s*/\d+"), "続けの区切りが「・」ではありません（「、」「,」は参照と参照の間に使う）", "・"),
    (re.compile(r"\s*[~\-–−]\s*/?\d+" + END), "範囲の印が「〜」ではありません（はじめの番号だけを読みます）", "〜"),
    (re.compile(r"(?:\s+[〜～]\s*|[〜～]\s+)/?\d+"), "範囲の「〜」の前後に空白があります", "〜"),
    (re.compile(r"・\d+" + END), "続けの番号の前に「/」がありません（続けの番号を読みません）", "・/"),
    (re.compile(r"\s*[/／]\s*\d+"), "行の番号の前の「/」の書き方が違います（空白・全角の「／」・「/」の重なり）", "/"),
]
# 書く形でない、参照らしいもの（書く形の参照を除いた残りから探す）
LOOSE_FULL = re.compile(r"(?<![A-Za-z0-9_-])(?:S-\d{1,3}(?:-\d{1,4})?(?:[〜～]\d+)?\s*[/／\-_:：]\s*|S-\d{1,3}-\d{1,4}\s*)"
                        r"D-\d{1,6}(?!\d)(?:\s*[/／]\s*\d+)?")  # 空白だけで区切ったものは、書類の番号まであるときだけ
LOOSE_ITEM = re.compile(r"(?<![A-Za-z0-9_/／-])D-\d{1,6}(?!\d)(?:\s*[/／]\s*\d+|\s*の\s*\[\d+\])")
LOOSE_DR = re.compile(r"(?<![A-Za-z0-9_-])DR-\d+(?!\d)")
STRICT_FULL = re.compile(r"^S-\d{2}-\d{3}(?:[〜～]\d{3})?/D-\d{5}(?:/\d+)?$")


def _why_full(tok):
    """書く形でない「S-…D-…」の、いけないところ"""
    out = []
    if "／" in tok:
        out.append("全角の「／」があります")
    if re.search(r"\s", tok):
        out.append("参照の中に空白があります")
    m = re.match(r"S-(\d+)(?:-(\d+))?", tok)
    if m and m.group(2) is None and len(m.group(1)) == 2:
        out.append("書類の種類（S-xx）だけで、書類の番号がありません（その種類の書類が2つになると読めなくなります）")
    elif m and (len(m.group(1)) != 2 or (m.group(2) is not None and len(m.group(2)) != 3)):
        out.append("書類の番号の桁が違います（S- の後に2桁、- の後に3桁）")
    if re.search(r"\d\s*[-_:：]\s*D-|\d\s+D-|\dD-", tok):
        out.append("書類と見出しの間が「/」ではありません")
    d = re.search(r"D-(\d+)", tok)
    if d and len(d.group(1)) != 5:
        out.append("見出しの番号の桁が違います（D- の後に5桁）")
    return out or ["書く形になっていません"]


def _fix_full(tok, types=None):
    """直した形の案（決まらなければ None）"""
    t = re.sub(r"\s+", "", tok.replace("／", "/"))
    t = re.sub(r"^(S-\d+(?:-\d+)?(?:[〜～]\d+)?)[-_:：]?(D-)", r"\1/\2", t)
    m = re.match(r"^S-(\d{2})/", t)
    if m and types and len(types.get(f"S-{m.group(1)}", [])) == 1:
        t = types[f"S-{m.group(1)}"][0] + t[4:]
    return t if STRICT_FULL.match(t) else None


def check(text, where="design", types=None):
    """参照のように見えて、書く形になっていないもの。[{start, end, text, why, fix}]（fix は直した形の案か None）
    where: design（設計書の行・添付・モックのコメント・決定の記録・提案）・comment（本体コードと DDL のコメント）・tag（@Tag の値）
    types: {書類の種類: [書類実体]}（「S-20/…」を直した形の案にするため。なくてもよい）"""
    if where == "tag":
        return _check_tag(text, types)
    out, buf = [], list(text)

    def found(s, e, why, fix):
        out.append({"start": s, "end": e, "text": text[s:e], "why": why, "fix": fix})

    def blank(s, e):
        buf[s:e] = " " * (e - s)

    def follow(s, p, head):
        """書く形の参照のはじめ（text[s:p]）の後の、行の番号・続け・範囲を読む。書き間違いがあれば、参照ごとに1つにまとめて出す
        （直した形の案は参照の全体）。読んだところの終わりを返す"""
        fixed, whys = text[s:p], []
        if head:
            m = W_SLASH_NUM.match(text, p)
            if m:
                fixed, p = fixed + m.group(0), m.end()
            else:
                b = W_LOCAL.match(text, p)
                if b:
                    return b.end()
        while True:
            m = W_CONT.match(text, p)
            if m:
                fixed, p = fixed + m.group(0), m.end()
                continue
            for rx, why, mark in AFTER:
                a = rx.match(text, p)
                if a:
                    num = re.search(r"(D-\d{5}(?:/\d+)?|\d+)$", text[p:a.end()]).group(1)
                    if mark == "・":
                        fixed += "・" + (num if num.startswith("D-") else "/" + num)
                    else:
                        fixed += {"〜": "〜/", "・/": "・/", "/": "/"}[mark] + num
                    if why not in whys:
                        whys.append(why)
                    p = a.end()
                    break
            else:
                break
        if whys:
            found(s, p, "。".join(whys), fixed if fixed != text[s:p] else None)
        return p

    for m in W_HEAD.finditer(text):
        blank(m.start(), follow(m.start(), m.end(), True))
    for m in LOOSE_FULL.finditer("".join(buf)):
        tok = m.group(0)
        found(m.start(), m.end(), "。".join(_why_full(tok)), _fix_full(tok, types))
        blank(m.start(), m.end())
    if where == "design":  # 書類の番号のない「D-xxxxx/n」の続け・範囲
        for m in W_ITEM.finditer("".join(buf)):
            blank(m.start(), follow(m.start(), m.end(), False))
    masked = "".join(buf)
    for m in LOOSE_ITEM.finditer(masked):
        tok = m.group(0)
        d = re.match(r"D-(\d+)", tok)
        why = []
        if "／" in tok:
            why.append("全角の「／」があります")
        if re.search(r"\s[/／]|[/／]\s", tok):
            why.append("参照の中に空白があります")
        if len(d.group(1)) != 5:
            why.append("見出しの番号の桁が違います（D- の後に5桁）")
        if where == "comment" and not why:
            why.append("コードでは、書類の番号のない参照（D-xxxxx/n・D-xxxxx の [n]）を読みません（どの書類か決まらない）")
        if why:
            found(m.start(), m.end(), "。".join(why), None)
            blank(m.start(), m.end())
    if where == "design":
        for m in LOOSE_DR.finditer("".join(buf)):
            if not DR_RE.fullmatch(m.group(0)):
                found(m.start(), m.end(), "決定の記録の番号の桁が違います（DR- の後に4桁）", None)
    return sorted(out, key=lambda o: o["start"])


def _check_tag(value, types=None):
    if tag_kind(value) or not re.search(r"(?<![A-Za-z0-9_-])[SD]-\d", value):
        return []
    rs = [r for r in parse(value) if r["kind"] in ("line", "heading") and r["doc"] and len(r["doc"]) == 8]
    ids = []
    for r in rs:
        i = f"{r['doc']}/{r['item']}" + (f"/{r['num']}" if r["num"] else "")
        if i not in ids:
            ids.append(i)
    if len(ids) > 1 and not check(value):
        return [{"start": 0, "end": len(value), "text": value, "why": "@Tag の値は行 ID 1つだけです（続け・範囲は読みません）",
                 "fix": " ".join(f'@Tag("{i}")' for i in ids)}]
    inner = check(value)
    why = "。".join(o["why"] for o in inner) or ("@Tag の値は「S-xx-xxx/D-xxxxx/n」の全体だけです（前後に言葉を付けない。"
                                              "書類の番号のない D-xxxxx/n は読みません）")
    fix = None
    if len(inner) == 1 and inner[0]["fix"] and inner[0]["start"] == 0 and inner[0]["end"] == len(value):
        fix = f'@Tag("{inner[0]["fix"]}")'
    elif len(ids) == 1 and not inner:
        fix = f'@Tag("{ids[0]}")'
    return [{"start": 0, "end": len(value), "text": value, "why": why, "fix": fix}]

# ================================================================ コードの読む所

LINE_ID = r"S-\d{2}-\d{3}/D-\d{5}/\d+"
HEAD_ID = r"S-\d{2}-\d{3}/D-\d{5}"
TAG_RE = re.compile(r'@Tag\(\s*"([^"]*)"\s*\)')
LINE_RE = re.compile(rf"^{LINE_ID}$")
HEAD_RE = re.compile(rf"^{HEAD_ID}$")

DEFAULTS = {"test": "src/test/**/*.java", "ddl": "db/**/*.sql", "main": "src/main/**"}
ENV = {"test": "TAZUNA_REF_TESTS", "ddl": "TAZUNA_REF_DDL", "main": "TAZUNA_REF_MAIN"}
SIDES = ("test", "main", "ddl")  # 出す順
LABEL = {"test": "テスト（@Tag）", "main": "本体コード", "ddl": "DDL"}

C_LIKE = {".java", ".kt", ".kts", ".groovy", ".scala", ".js", ".mjs", ".ts", ".tsx", ".jsx", ".css", ".scss",
          ".c", ".h", ".cpp", ".cs", ".go", ".swift", ".rs"}
HASH = {".yml", ".yaml", ".properties", ".sh", ".py", ".toml", ".conf", ".rb"}
MARKUP = {".html", ".htm", ".xml", ".vue"}
SKIP = {".class", ".jar", ".png", ".jpg", ".jpeg", ".gif", ".ico", ".pdf", ".xlsx", ".zip", ".woff", ".woff2", ".ttf"}


def patterns():
    """{側: [ファイルの形]}"""
    return {s: (os.environ.get(ENV[s]) or DEFAULTS[s]).split() for s in DEFAULTS}


def files(root, pats=None):
    """{リポジトリからのパス: 側}。テスト・DDL・本体の順で先に当てはまった側"""
    pats = pats or patterns()
    out = {}
    for side in ("test", "ddl", "main"):
        for p in pats[side]:
            for path in glob.glob(os.path.join(root, p), recursive=True):
                if not os.path.isfile(path) or os.path.splitext(path)[1].lower() in SKIP:
                    continue
                rel = os.path.relpath(path, root).replace(os.sep, "/")
                out.setdefault(rel, side)
    return dict(sorted(out.items()))


# ---------------------------------------------------------------- @Tag

def tag_kind(value):
    """@Tag の値の種類。line（行）・heading（見出しまで）・None（行 ID ではない）"""
    if LINE_RE.match(value):
        return "line"
    if HEAD_RE.match(value):
        return "heading"
    return None


def tag_ids(text):
    """本文の @Tag のうち、行 ID（S-xx-xxx/D-xxxxx/n）の値。見出しまでのものは入れない（report.py の数え方）"""
    return [v for v in TAG_RE.findall(text) if tag_kind(v) == "line"]


def tags(text):
    """[(行番号, 値, line か heading)]。行 ID でない値（REQ-xxx など）は入れない"""
    out = []
    for m in TAG_RE.finditer(text):
        k = tag_kind(m.group(1))
        if k:
            out.append((text.count("\n", 0, m.start()) + 1, m.group(1), k))
    return out


# ---------------------------------------------------------------- コメント

def _c_like(text, sql=False):
    """「//」（sql なら「--」）「/* */」のコメントと、sql なら '…' の文字列の範囲。ほかの言語の文字列の中は飛ばす"""
    out, i, n = [], 0, len(text)
    line = "--" if sql else "//"
    while i < n:
        c = text[i]
        if text.startswith(line, i):
            e = text.find("\n", i)
            e = n if e < 0 else e
            out.append((i + 2, e))
            i = e
        elif text.startswith("/*", i):
            e = text.find("*/", i + 2)
            e = n if e < 0 else e
            out.append((i + 2, e))
            i = e + 2
        elif sql and c == "'":
            j = i + 1
            while j < n:
                if text[j] == "'" and text[j + 1:j + 2] == "'":
                    j += 2
                    continue
                if text[j] == "'":
                    break
                j += 1
            out.append((i + 1, j))
            i = j + 1
        elif not sql and (c == '"' or c == "'" or c == "`"):
            q = '"""' if text.startswith('"""', i) else c
            j = i + len(q)
            while j < n and not text.startswith(q, j):
                if text[j] == "\\":
                    j += 1
                elif text[j] == "\n" and len(q) == 1 and c != "`":
                    break  # 閉じていない文字列は行の終わりまで
                j += 1
            i = j + len(q)
        else:
            i += 1
    return out


def _hash(text):
    out = []
    for m in re.finditer(r"(?m)(?:^|(?<=\s))#(.*)$", text):
        out.append((m.start(1), m.end(1)))
    return out


def _markup(text):
    return [(m.start(1), m.end(1)) for m in re.finditer(r"<!--(.*?)-->", text, re.S)]


def comments(text, rel):
    """コメント（DDL は文字列も）の範囲 [(はじめ, 終わり)]。知らない拡張子はファイル全体"""
    ext = os.path.splitext(rel)[1].lower()
    if ext in C_LIKE:
        return _c_like(text)
    if ext == ".sql":
        return _c_like(text, sql=True)
    if ext in MARKUP:
        return _markup(text)
    if ext in HASH:
        return _hash(text)
    return [(0, len(text))]


EXACT_FORMS = ("full", "chain", "heading")  # 書類の番号を書いた参照と、そのすぐ後の続け・範囲


def comment_refs(text, rel):
    """コメントの中の参照。[(行番号, 行 ID か 見出し ID, line か heading)]"""
    out, seen = [], set()
    for s, e in comments(text, rel):
        body = text[s:e]
        if "S-" not in body:
            continue
        for r in parse(body):
            if r["form"] not in EXACT_FORMS or r["kind"] not in ("line", "heading") or not r["doc"] or len(r["doc"]) != 8:
                continue
            n = text.count("\n", 0, s + r["start"]) + 1
            to = f"{r['doc']}/{r['item']}" + (f"/{r['num']}" if r["num"] else "")
            if (n, to) not in seen:
                seen.add((n, to))
                out.append((n, to, r["kind"]))
    return out


def read(path):
    try:
        with open(path, encoding="utf-8") as fp:
            return fp.read()
    except (UnicodeDecodeError, OSError):
        return None


def scan(root, pats=None):
    """コード側の参照。[{to, kind, side, form, file, line}]。form は tag（@Tag）か comment"""
    out = []
    for rel, side in files(root, pats).items():
        text = read(os.path.join(root, rel))
        if not text or "S-" not in text:
            continue
        if side == "test":
            rows = [(n, v, k, "tag") for n, v, k in tags(text)]
        else:
            rows = [(n, v, k, "comment") for n, v, k in comment_refs(text, rel)]
        for n, v, k, form in rows:
            out.append({"to": v, "kind": k, "side": side, "form": form, "file": rel, "line": n})
    return out
