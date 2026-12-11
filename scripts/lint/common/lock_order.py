"""ロックの共通順（方式設計書 S-11 の D-06007）と、DDL の外部キーの連鎖が食い違っていないかを確かめる（COMMON-013）。

親の行を消すと、外部キーの ON DELETE CASCADE / SET NULL で、DB は子の行も親の後にロックする。
共通順の中で子が親より前にあると、「子→親」の順でロックする処理と「親→子（連鎖）」の削除が逆順になり、デッドロックの元になる。

  - エラー: 親と子の両方が共通順にあり、子が親より前にある
  - 警告:   共通順にある親から連鎖する子が、共通順にない（子をどこでロックするかが決まっていない）

共通順は D-06007 の行のうち「A→B→C」のように3つ以上を矢印でつないだ並びのいちばん長いもの（廃止の行は除く）。
並びの名前は、テーブル一覧（S-20 の D-05020「- [n] table 論理名（種別）」）の論理名でテーブルに引き当てる。

    python3 lock_order.py <リポジトリのルート>
"""
import glob
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "design"))
import catalog  # noqa: E402

RULE = "COMMON-013"
REF = "方式設計書の D-06007（ロックの順序）・db/schema/*.sql の外部キー"
ORDER_DOC, ORDER_ITEM = "S-11", "D-06007"
TABLE_DOC, TABLE_ITEM = "S-20", "D-05020"
CHAIN_RE = re.compile(r"[^\s（）()、。,→]+(?:\s*→\s*[^\s（）()、。,→]+){2,}")
FK_RE = re.compile(r"(?:CONSTRAINT\s+\w+\s+)?FOREIGN\s+KEY\s*\([^)]*\)\s*REFERENCES\s+(?:\w+\.)?\"?(\w+)\"?\s*\([^)]*\)"
                   r"\s*(?:ON\s+UPDATE\s+\w+(?:\s+\w+)?\s*)?ON\s+DELETE\s+(CASCADE|SET\s+NULL|SET\s+DEFAULT)", re.I)
INLINE_FK_RE = re.compile(r"REFERENCES\s+(?:\w+\.)?\"?(\w+)\"?\s*\([^)]*\)\s*ON\s+DELETE\s+(CASCADE|SET\s+NULL|SET\s+DEFAULT)", re.I)


def doc_lines(design, prefix, item):
    """[(行ID, 本文)]。prefix で始まる書類の item の行（廃止の行は除く）"""
    out = []
    for inst, name in sorted(catalog.design_files(design).items()):
        if not inst.startswith(prefix + "-"):
            continue
        _, lines, _ = catalog.parse_design(open(os.path.join(design, name), encoding="utf-8").read())
        for _, num, text, under in lines:
            if num is not None and under == item and not text.startswith("（廃止"):
                out.append((catalog.line_id(inst, under, num), text))
    return out


def logical_names(design):
    """{論理名: テーブル名（小文字）}"""
    out = {}
    for _, text in doc_lines(design, TABLE_DOC, TABLE_ITEM):
        m = re.match(r"\s*([A-Za-z][A-Za-z0-9_]*)\s+([^（(\s]+)", text)
        if m:
            out[m.group(2)] = m.group(1).lower()
    return out


def resolve(word, names):
    """並びの名前をテーブルに引き当てる。完全一致 → 論理名が名前を含む（いちばん短いもの） → 名前が論理名を含む"""
    word = word.strip()
    if word in names:
        return names[word]
    if re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", word):
        return word.lower()
    cands = sorted((n for n in names if word in n), key=len) or sorted((n for n in names if n in word), key=len, reverse=True)
    return names[cands[0]] if cands else None


def lock_order(design, names):
    """(行ID, [(名前, テーブル or None)])。いちばん長い並び"""
    best = (None, [])
    for lid, text in doc_lines(design, ORDER_DOC, ORDER_ITEM):
        for m in CHAIN_RE.finditer(text):
            words = [w.strip() for w in m.group(0).split("→")]
            if len(words) > len(best[1]):
                best = (lid, [(w, resolve(w, names)) for w in words])
    return best


def foreign_keys(root):
    """[(子テーブル, 親テーブル, ON DELETE の動き, ファイル)]"""
    out = []
    for p in sorted(glob.glob(os.path.join(root, "db", "schema", "*.sql"))):
        text = open(p, encoding="utf-8").read()
        for m in re.finditer(r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?(?:\w+\.)?\"?(\w+)\"?\s*\((.*?)\n\s*\)\s*;", text, re.S | re.I):
            child, body = m.group(1).lower(), m.group(2)
            seen = set()
            for fm in list(FK_RE.finditer(body)) + list(INLINE_FK_RE.finditer(body)):
                key = (fm.group(1).lower(), fm.start())
                parent = fm.group(1).lower()
                if (parent, re.sub(r"\s+", " ", fm.group(2).upper())) in seen:
                    continue
                seen.add((parent, re.sub(r"\s+", " ", fm.group(2).upper())))
                if parent != child:
                    out.append((child, parent, re.sub(r"\s+", " ", fm.group(2).upper()), os.path.relpath(p, root)))
    return out


def main(root):
    design = os.path.join(root, "docs", "design")
    if not os.path.isdir(design) or not os.path.isdir(os.path.join(root, "db", "schema")) or catalog.load(design) is None:
        return 0
    names = logical_names(design)
    lid, chain = lock_order(design, names)
    if not chain:
        return 0
    errors = 0
    pos = {}
    for i, (w, t) in enumerate(chain):
        if t is None:
            print(f"WARN  [{RULE}] {lid} : ロックの順の「{w}」がテーブル一覧（{TABLE_DOC} の {TABLE_ITEM}）の論理名にありません", file=sys.stderr)
        else:
            pos.setdefault(t, i)
    order_txt = "→".join(w for w, _ in chain)
    for child, parent, action, path in foreign_keys(root):
        if parent not in pos:
            continue
        if child in pos and pos[child] < pos[parent]:
            errors += 1
            print(f"ERROR [{RULE}] {path}\n"
                  f"  内容: {child} は {parent} を参照し、親を消すと ON DELETE {action} で子もロックされます（親→子）。"
                  f"ロックの順（{lid}: {order_txt}）では {child} が {parent} より前です\n"
                  f"  理由: 子→親の順でロックする処理と、親の削除（親→子）が逆順になり、デッドロックの元になります\n"
                  f"  修正: ロックの順で {child} を {parent} より後に置くか、外部キーの ON DELETE をやめて削除の順を処理で決めてください\n"
                  f"  参照: {REF}", file=sys.stderr)
        elif child not in pos:
            print(f"WARN  [{RULE}] {path} : {child} は {parent} から ON DELETE {action} で連鎖しますが、ロックの順（{lid}）にありません。"
                  f"{child} を更新する処理があるなら、順のどこでロックするかを {lid.rsplit('/', 1)[0]} に書いてください", file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else os.environ.get("TAZUNA_ROOT", os.getcwd())))
