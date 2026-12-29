"""テストコード・本体コード・DDL に書いた設計書の行 ID を読む（読むだけ）。refs.py・report.py・Lint（COMMON-023）が使う。

読む所（どれも空白で区切ったファイルの形。環境変数で変えられる）:
  テスト  TAZUNA_REF_TESTS（既定 "src/test/**/*.java"）  @Tag("…") の値だけ
  本体    TAZUNA_REF_MAIN （既定 "src/main/**"）           コメントの中だけ
  DDL     TAZUNA_REF_DDL  （既定 "db/**/*.sql"）           コメントと文字列（COMMENT ON の説明）の中だけ
同じファイルが2つに当てはまるときは、テスト・DDL・本体の順で先のものにする。

読む形（言葉が似ているだけの推定はしない）:
  @Tag の値: 値の全体が「S-xx-xxx/D-xxxxx/n」（行）か「S-xx-xxx/D-xxxxx」（見出しまで）のものだけ。REQ-xxx などは読まない
  コメント: 「S-xx-xxx/D-xxxxx/n」「S-xx-xxx/D-xxxxx」と、そのすぐ後の続け「・/8」「・D-xxxxx/n」・範囲「/5〜/7」だけ。
            書類の番号のない「D-xxxxx/n」・書類の種類だけの「S-20/D-…」・「[n]」は、どの書類か決まらないので読まない
コメントの見分け方: .java などは「//」「/* */」（文字列の中は除く）、.sql は「--」「/* */」と '…'、
.html・.xml は「<!-- -->」、.yml・.properties などは「#」。それ以外の拡張子はファイル全体を読む。
"""
import glob
import os
import re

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


def comment_refs(text, rel, parse):
    """コメントの中の参照。[(行番号, 行 ID か 見出し ID, line か heading)]。parse は refs.parse"""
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


def scan(root, parse, pats=None):
    """コード側の参照。[{to, kind, side, form, file, line}]。form は tag（@Tag）か comment"""
    out = []
    for rel, side in files(root, pats).items():
        text = read(os.path.join(root, rel))
        if not text or "S-" not in text:
            continue
        if side == "test":
            rows = [(n, v, k, "tag") for n, v, k in tags(text)]
        else:
            rows = [(n, v, k, "comment") for n, v, k in comment_refs(text, rel, parse)]
        for n, v, k, form in rows:
            out.append({"to": v, "kind": k, "side": side, "form": form, "file": rel, "line": n})
    return out
