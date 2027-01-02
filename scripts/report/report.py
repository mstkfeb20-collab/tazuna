"""開発期間のレポート。git・設計書・要件・作業一覧・テスト・CI の結果を読んで集めるだけで、何も書き換えない。

    python3 scripts/report/report.py pr --base origin/develop --body-file pr.md [--surefire target/surefire-reports] [--lint ok|ng]
                                        [--quality <JaCoCo・PIT・SpotBugs の結果のフォルダ>]
    python3 scripts/report/report.py daily --branch develop [--since "24 hours ago"]

pr:    PR 単位。対象要件ごとに、テスト仕様の行がテストで確かめられたか、作業一覧の行のうち未対応にしたもの、
       テストの結果、保護ファイルに触れていないかを出す。CI が PR にコメントする。
daily: ブランチ単位で1日1回。前回から状態が変わった書類、テストありになった要件、入った PR を出す。
       対象のブランチは統合ブランチ（develop など）。main を商用リリース版にする運用では main を対象にしない。

つなぎ目の決まり（docs/requirements/README.md）
  - テストには、確かめたテスト仕様の行 ID を @Tag で付ける（例 @Tag("S-26-002/D-15001/3")）
  - PR の本文には、作業一覧の行のうち対応しなかったものを「未対応: 行ID（理由）」の行で書く
  - 実装・テストの根拠に、転記先にない設計書の行を使ったときは「設計書から: 行ID（理由）」の行で書く。
    レポートは、それが転記先にあるか（見なくてよかった）、ないか（転記の漏れか置き場所の誤り）を分けて出す
"""
import argparse
import fnmatch
import glob
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

ROOT = os.environ.get("TAZUNA_ROOT") or subprocess.run(
    ["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True).stdout.strip() or os.getcwd()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "design"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import catalog  # noqa: E402
import code_refs  # noqa: E402  @Tag の読み方（refs.py・Lint COMMON-023 と共通）

LID = r"S-\d{2}-\d{3}/D-\d{5}/\d+"
LID_RE = re.compile(LID)
REQ_RE = re.compile(r"REQ-\d+")
ENTRY_RE = re.compile(rf"^- (?:\[[ x]\] )?(.*)（({LID})・[^）]*）")
TEST_DIRS = os.environ.get("TAZUNA_TEST_DIRS", "src/test tests").split()
CODE_DIRS = os.environ.get("TAZUNA_CODE_DIRS", "src/main").split()
LABEL_RE = re.compile(r"^([A-Z]{1,3}-?\d{2,3})")


def read(path):
    with open(path, encoding="utf-8") as fp:
        return fp.read()


# ---- 読み取り（どのツリーでも同じように読む。日次では前日のコミットのツリーも読む） ----

def requirements(root):
    """{REQ: ファイル}, {ファイル: [(行ID, 本文)]}（テスト仕様の節の、### より前の行）"""
    reqs, specs = {}, {}
    for path in sorted(glob.glob(os.path.join(root, "docs", "requirements", "*.md"))):
        rel = os.path.relpath(path, root)
        section = None
        for line in read(path).splitlines():
            if line.startswith("## "):
                m = REQ_RE.match(line[3:].strip())
                if m:
                    reqs[m.group(0)] = rel
                section = "spec" if line[3:].startswith("テスト仕様") else None
            elif line.startswith("### "):
                section = None if section == "spec" else section
            elif section == "spec":
                m = ENTRY_RE.match(line)
                if m:
                    specs.setdefault(rel, []).append((m.group(2), m.group(1)))
    return reqs, specs


def undecided_reqs(root):
    """背景・見出しと「未決」のほかに行がない要件ファイル（完了条件もテスト仕様も条件もまだない）の REQ の集合。実装できるものがない"""
    out = set()
    for path in sorted(glob.glob(os.path.join(root, "docs", "requirements", "*.md"))):
        text = read(path)
        items = [s for s in (line.strip() for line in text.splitlines()) if s.startswith("- ")]
        if any(not s.startswith(("- 背景:", "- 完了条件:", "- 未決")) for s in items):
            continue
        out |= {m.group(0) for l in text.splitlines() if l.startswith("## ") for m in [REQ_RE.match(l[3:].strip())] if m}
    return out


def proposal_reqs(root):
    """「未決（案）」の行（土台で（案）のまま転記された行）が残る要件ファイルの REQ の集合。機能を仕上げてから実装する"""
    out = set()
    for path in sorted(glob.glob(os.path.join(root, "docs", "requirements", "*.md"))):
        text = read(path)
        if any(line.strip().startswith("- 未決（案）") for line in text.splitlines()):
            out |= {m.group(0) for l in text.splitlines() if l.startswith("## ") for m in [REQ_RE.match(l[3:].strip())] if m}
    return out


def tasks(root):
    """[(行ID, 本文, 作業一覧のファイル)]"""
    out = []
    for path in sorted(glob.glob(os.path.join(root, "docs", "tasks", "*.md"))):
        rel = os.path.relpath(path, root)
        for line in read(path).splitlines():
            m = ENTRY_RE.match(line)
            if m and line.startswith("- [ ] "):
                out.append((m.group(2), m.group(1), rel))
    return out


def test_refs(root):
    """{行ID か REQ: {テストのファイル}}"""
    refs = {}
    for d in TEST_DIRS:
        for dirpath, _, names in os.walk(os.path.join(root, d)):
            for n in names:
                path = os.path.join(dirpath, n)
                try:
                    text = read(path)
                except (UnicodeDecodeError, OSError):
                    continue
                rel = os.path.relpath(path, root)
                for key in set(LID_RE.findall(text)) | set(REQ_RE.findall(text)):
                    refs.setdefault(key, set()).add(rel)
    return refs


def req_labels(root):
    """{REQ: 見出しの名前}（「SC-11予約取消（画面設計書）」など）"""
    out = {}
    for path in sorted(glob.glob(os.path.join(root, "docs", "requirements", "*.md"))):
        for line in read(path).splitlines():
            m = re.match(r"^## (REQ-\d+)\s*(.*)$", line)
            if m:
                out[m.group(1)] = m.group(2).strip()
    return out


def instance_refs(root, refs=None):
    """テストとコードが行IDで指している書類実体ID（S-xx-yyy）"""
    out = {k.split("/")[0] for k in (test_refs(root) if refs is None else refs) if "/" in k}
    for d in CODE_DIRS:
        for dirpath, _, names in os.walk(os.path.join(root, d)):
            for n in names:
                try:
                    text = read(os.path.join(dirpath, n))
                except (UnicodeDecodeError, OSError):
                    continue
                out |= {lid.split("/")[0] for lid in LID_RE.findall(text)}
    return out


def untested_split(root, reqs, refs):
    """要件のタグのテストがない要件を、(付け忘れの見込み, 手がかりなし) に分ける。
    付け忘れの見込み: その要件の書類（REQ-AABBB なら S-AA-BBB）の行を、テストかコードが指している（作ってあるが要件のタグがない）。
    手がかりなし: どこからも指されていない（作っていないか、作ったが設計の行も要件も指していない）"""
    seen = instance_refs(root, refs)
    tagless, none = [], []
    for r in sorted(reqs):
        if r in refs:
            continue
        m = re.match(r"REQ-(\d{2})(\d{3})$", r)
        (tagless if m and f"S-{m.group(1)}-{m.group(2)}" in seen else none).append(r)
    return tagless, none


def issues_for(reqs, labels, issues):
    """{REQ: [issue の番号]}。issues: [(番号, 題, 本文)]。
    REQ が題か本文に出ているか、見出しの頭の ID（SC-11・J180 など）が題に出ていれば結ぶ
    （本文の ID は「範囲外: J120」のような言及が多いので見ない）"""
    out = {}
    for r in reqs:
        m = LABEL_RE.match(labels.get(r, ""))
        req_pat = re.compile(re.escape(r) + r"(?![0-9])")
        id_pat = re.compile(r"(?<![A-Za-z0-9-])" + re.escape(m.group(1)) + r"(?![0-9])") if m else None
        nums = [n for n, title, body in issues
                if req_pat.search(title + "\n" + body) or (id_pat and id_pat.search(title))]
        if nums:
            out[r] = nums
    return out


def doc_states(root):
    """{書類実体ID: (名前, 状態)}。状態はそのツリーの中だけで決める（未着手・必須不足・（案）あり・完了・書かない・廃止）。
    （案）あり は、必須の見出しは埋まったが業務の見出しに「（案）」が残るもの（id_design.py progress と同じ）"""
    folder = os.path.join(root, "docs", "design")
    if not os.path.isfile(os.path.join(folder, "ID設計.md")):
        return {}
    cat = catalog.load(folder)
    files = catalog.design_files(folder)
    out = {}
    for inst, r in cat.instances.items():
        if r["作成"] in ("書かない", "廃止"):
            out[inst] = (r["名前"], r["作成"])
            continue
        name = files.get(inst)
        if not name:
            out[inst] = (r["名前"], "未着手")
            continue
        _, lines, na = catalog.parse_design(read(os.path.join(folder, name)))
        written = {u for _, n, t, u in lines if n and not t.startswith("（廃止）")}
        props = any(n and t.startswith("（案）") and (cat.items.get(u) or {}).get("業務承認") == "要" for _, n, t, u in lines)
        need = {i for i, rec in cat.records.get(r["書類ID"], {}).items() if rec["記載"] == "必須"}
        if not written:
            out[inst] = (r["名前"], "未着手")
        else:
            out[inst] = (r["名前"], ("（案）あり" if props else "完了") if need <= (written | na) else "必須不足")
    return out


def surefire(folder):
    """(件数, 失敗, エラー, 飛ばした, [失敗したテスト])。結果がなければ None"""
    files = glob.glob(os.path.join(folder, "TEST-*.xml")) if folder else []
    if not files:
        return None
    total = fail = err = skip = 0
    failed = []
    for f in files:
        suite = ET.parse(f).getroot()
        total += int(suite.get("tests", 0))
        fail += int(suite.get("failures", 0))
        err += int(suite.get("errors", 0))
        skip += int(suite.get("skipped", 0))
        for case in suite.iter("testcase"):
            if case.find("failure") is not None or case.find("error") is not None:
                failed.append(f"{case.get('classname')}.{case.get('name')}")
    return total, fail, err, skip, failed


def quality(folder):
    """単体のゲートの結果。{"分岐カバレッジ": (網羅, 全体), "ミューテーション": (検出, 全体), "セキュリティ": [指摘]}。ないものは入れない"""
    out = {}
    if not folder or not os.path.isdir(folder):
        return out
    found = {os.path.basename(p): p for p in glob.glob(os.path.join(folder, "**", "*.xml"), recursive=True)}
    if "jacoco.xml" in found:
        for c in ET.parse(found["jacoco.xml"]).getroot().findall("counter"):
            if c.get("type") == "BRANCH":
                hit, miss = int(c.get("covered", 0)), int(c.get("missed", 0))
                out["分岐カバレッジ"] = (hit, hit + miss)
    if "mutations.xml" in found:
        ms = ET.parse(found["mutations.xml"]).getroot().findall("mutation")
        out["ミューテーション"] = (sum(1 for m in ms if m.get("detected") == "true"), len(ms))
    if "spotbugsXml.xml" in found:
        out["セキュリティ"] = [f"{b.get('type')}（{(b.find('Class') if b.find('Class') is not None else b).get('classname', '')}）"
                             for b in ET.parse(found["spotbugsXml.xml"]).getroot().iter("BugInstance")]
    return out


METHOD_RE = re.compile(r"\bvoid\s+\w+\s*\(")


def rewritten_design_tests(base):
    """設計の行が変わっていないのに、設計由来（行IDの @Tag 付き）のテストの既存の行を書き換えたもの。[(ファイル, [行ID])]
    期待値を実装に合わせて直すと、テストは通るが設計どおりかは確かめなくなる。設計（転記先）を変えた PR は対象にしない"""
    changed = git("diff", "--name-only", f"{base}...HEAD").stdout.splitlines()
    if any(p.startswith("docs/requirements/") for p in changed):
        return []
    out = []
    for path in [p for p in changed if p.startswith("src/test/") and p.endswith(".java")]:
        old = git("show", f"{base}:{path}")
        if old.returncode != 0:
            continue  # 新しく足したテスト
        lines = old.stdout.splitlines()
        removed = []
        for h in re.finditer(r"^@@ -(\d+)(?:,(\d+))? ", git("diff", "-U0", f"{base}...HEAD", "--", path).stdout, re.M):
            start, count = int(h.group(1)), int(h.group(2) if h.group(2) is not None else 1)
            removed += range(start, start + count)
        ids = set()
        for n in removed:
            i = n - 1
            while i >= 0 and not METHOD_RE.search(lines[i]):  # 書き換えた行を含むテストメソッドの宣言まで戻る
                i -= 1
            j = i - 1
            while j >= 0 and lines[j].strip().startswith("@"):  # そのメソッドの注釈
                ids.update(code_refs.tag_ids(lines[j]))
                j -= 1
        if ids:
            out.append((path, sorted(ids)))
    return out


def git(*args, cwd=None):
    return subprocess.run(["git", "-C", cwd or ROOT, *args], capture_output=True, text=True)


def protected_patterns(root):
    path = os.path.join(root, ".github", "hooks", "protected-paths.txt")
    if not os.path.isfile(path):
        return []
    return [p.strip() for p in read(path).splitlines() if p.strip() and not p.startswith("#")]


# ---- PR 単位 ----

def body_lines(body, label):
    """本文の「ラベル: …」の行（引用・コードの中は除く）"""
    out, fence = [], False
    for line in (body or "").splitlines():
        if line.strip().startswith("```"):
            fence = not fence
            continue
        if not fence and re.match(rf"^[ \t]*(?:[-*][ \t]+)?{label}[:：]", line):
            out.append(line.split(":", 1)[-1].split("：", 1)[-1].strip())
    return out


COMMENT_HEAD = "## コメントから（本文を直せなかったときの対応・未対応）"
COMMENT_LABELS = ("未対応", "対応", "設計書から")
REPORT_MARK = "<!-- tazuna:"


def with_comments(body, comments):
    """PR の本文に、コメントに書かれた「未対応:」「対応:」「設計書から:」の行を足す（古い順。後の行が前の行に勝つ）。
    Copilot などが PR の本文を直せず、コメントに書いたときのため。tazuna のレポートのコメントは読まない"""
    lines = []
    for c in comments or []:
        if (c or "").lstrip().startswith(REPORT_MARK):
            continue
        fence = False
        for line in (c or "").splitlines():
            if line.strip().startswith("```"):
                fence = not fence
                continue
            if not fence and re.match(rf"^[ \t]*(?:[-*][ \t]+)?(?:{'|'.join(COMMENT_LABELS)})[:：]", line):
                lines.append(line.strip())
    if not lines:
        return body or ""
    return (body or "").rstrip() + "\n\n" + COMMENT_HEAD + "\n\n" + "\n".join(lines) + "\n"


def _ids(line):
    return LID_RE.findall(line) + re.findall(r"S-\d{2}-\d{3}/D-\d{5}(?![/\d])", line)


def unhandled(body):
    """本文の「未対応: 行ID（理由）」の行（箇条書きの「- 未対応:」も）。{行ID か 見出しID: 理由}。
    後に「対応: 行ID」があれば（コメントから足した行など）、その行は対応済みとして外す"""
    out, fence = {}, False
    for raw in (body or "").splitlines():
        if raw.strip().startswith("```"):
            fence = not fence
            continue
        m = None if fence else re.match(r"^[ \t]*(?:[-*][ \t]+)?(未対応|対応)[:：](.*)$", raw)
        if not m:
            continue
        line = m.group(2).strip()
        for lid in _ids(line):
            if m.group(1) == "対応":
                out.pop(lid, None)
            else:
                reason = re.sub(rf"^.*?{re.escape(lid)}", "", line).strip(" 　（）()")
                out[lid] = reason or "（理由なし）"
    return out


def unhandled_kind(reason):
    """未対応の理由から行き先を分ける: 未決・土台・運用・試験・機能・その他"""
    if re.search(r"未決", reason):
        return "未決"
    if re.search(r"結合試験|総合試験|試験へ|受入試験|実機", reason):
        return "試験"
    if re.search(r"土台", reason):
        return "土台"
    if re.search(r"基盤|運用|インフラ|ロードバランサ", reason):
        return "運用"
    if re.search(r"機能|画面|処理|REQ-\d{5}|S-2\d-\d{3}", reason):
        return "機能"
    return "その他"


def pr_report(base, body, surefire_dir=None, lint=None, quality_dir=None, ready=None):
    reqs, specs = requirements(ROOT)
    refs = test_refs(ROOT)
    targets = [r for line in body_lines(body, "対象要件") for r in REQ_RE.findall(line)]
    skipped = unhandled(body)
    out = ["## tazuna の PR レポート", ""]
    if not targets:
        out += ["対象要件: なし（要件を実装しない PR）", ""]

    # 変えた設計書の担当（GitLab の無料版では CODEOWNERS が効かないので、ここで名指しする）
    folder0 = os.path.join(ROOT, "docs", "design")
    names = [os.path.basename(p) for p in git("diff", "--name-only", f"{base}...HEAD", "--", "docs/design").stdout.splitlines()]
    insts = sorted({m.group(1) for n in names if (m := re.match(r"(S-\d{2}-\d{3})_", n))})
    if insts and os.path.isfile(os.path.join(folder0, "ID設計.md")):
        cat0 = catalog.load(folder0)
        import owners
        own = owners.owners(folder0)
        rows, hand = [], []
        for i in insts:
            r = cat0.instances.get(i) or {}
            w, c = own.get(i, ([], []))
            if owners.sharing(own):
                rows.append(f"| {i} {r.get('名前', '')} | {'、'.join(x.label for x in w) or '—'} | "
                            f"{'、'.join(x.label for x in c) or '**担当なし**（書類一覧で決める）'} |")
                hand += [x.key for x in w + c if not x.account]
        if rows:
            out += ["### 変えた設計書の担当", "", "書く人はレビュー、確認する人は（案）と業務の正しさを見てください。", "",
                    "| 書類 | 書く人 | 確認する人 |", "| --- | --- | --- |"] + rows + [""]
            if hand:
                out += ["**アカウントのない担当**: " + "、".join(dict.fromkeys(hand))
                        + "。レビューの依頼が自動で届かないので、この PR のレビュアーに手で加えてください"
                        "（ID設計.xlsx の担当者シートにアカウントを書けば、次から CODEOWNERS で自動になります）", ""]

    # 対象要件ごとのテスト仕様の行
    files = sorted({reqs[t] for t in targets if t in reqs})
    if targets:
        out += ["### 対象要件とテスト", "", "| 要件 | テスト（要件 ID を付けたもの） |", "| --- | --- |"]
        for t in targets:
            n = len(refs.get(t, ()))
            out.append(f"| {t} | {'定義なし' if t not in reqs else (f'{n} ファイル' if n else '**なし**')} |")
        out.append("")
    for f in files:
        rows = specs.get(f, [])
        if not rows:
            continue
        tested = [lid for lid, _ in rows if lid in refs]
        listed = [lid for lid, _ in rows if lid not in refs and lid in skipped]
        missing = [(lid, t) for lid, t in rows if lid not in refs and lid not in skipped]
        out += [f"### テスト仕様の行（{f}）", "",
                f"テストで確かめた {len(tested)} ・ 未対応と書いた {len(listed)} ・ **どちらでもない {len(missing)}** （全 {len(rows)} 行）", ""]
        for lid, t in missing:
            out.append(f"- [ ] {lid} {t}")
        for lid in listed:
            out.append(f"- 未対応 {lid}: {skipped[lid]}")
        out.append("")

    # 作業一覧（対象要件の機能に属する書類の作業）
    folder = os.path.join(ROOT, "docs", "design")
    if targets and os.path.isfile(os.path.join(folder, "ID設計.md")):
        cat = catalog.load(folder)
        funcs = set()
        for t in targets:
            m = re.match(r"REQ-(\d{2})(\d{3})$", t)
            inst = f"S-{m.group(1)}-{m.group(2)}" if m else None
            if inst and inst in cat.instances and cat.function_of(inst):
                funcs.add(cat.function_of(inst))
        mine = [(lid, t, f) for lid, t, f in tasks(ROOT) if cat.function_of(lid.split("/")[0]) in funcs]
        if mine:
            listed = [lid for lid, _, _ in mine if lid in skipped]
            out += ["### 作業一覧", "",
                    f"この機能の作業 {len(mine)} 行のうち、未対応と書いたもの {len(listed)} 行（ほかは対応したものとして扱う）", ""]
            out += [f"- 未対応 {lid}: {skipped[lid]}" for lid in listed]
            out.append("")
        # ★ この機能の書類が先に決めている、共通の書類の空の必須見出し
        import gaps
        mystars = [(i, item, name) for i, item, name, users in gaps.stars(folder, cat)
                   if any(cat.function_of(u) in funcs for u, _ in users)]
        if mystars:
            keys = [f"{i}/{item}" for i, item, _ in mystars]
            out += ["### ★ この機能が先に決めている共通の見出し", "",
                    f"共通の書類の必須の見出しが空のまま、この機能の書類が先に決めているもの {len(mystars)} 件のうち、"
                    f"**扱いが書かれていない {sum(1 for k in keys if k not in skipped)} 件**"
                    "（設計書に共通の方針・機能に任せる旨・該当なし（理由）を書けば消える。今は直さないなら本文に「未対応: S-xx-nnn/D-xxxxx（理由）」）", ""]
            for (i, item, name), k in zip(mystars, keys):
                out.append(f"- 未対応 {k} {name}: {skipped[k]}" if k in skipped else f"- [ ] {k} {name}")
            out.append("")
        unknown = [lid for lid in skipped if lid not in {l for l, _, _ in mine} and lid not in {l for f in files for l, _ in specs.get(f, [])}
                   and lid not in {f"{i}/{item}" for i, item, _ in mystars}]
        if unknown:
            out += ["未対応に書いたが、この機能の作業・テスト仕様にない行: " + ", ".join(unknown), ""]

    # 設計書から直接読んだ行（根拠は転記先が原則。ここに出るものは、転記か設計書を直す候補）
    direct = {}
    for line in body_lines(body, "設計書から"):
        for lid in LID_RE.findall(line):
            direct[lid] = re.sub(rf"^.*?{re.escape(lid)}", "", line).strip(" 　（）()") or "（理由なし）"
    if direct:
        folder = os.path.join(ROOT, "docs", "design")
        import gaps
        live = {lid for _, _, rows in gaps.written(folder).values() for lid, _, _ in rows} \
            if os.path.isfile(os.path.join(folder, "ID設計.md")) else set()
        moved = "\n".join(read(p) for p in glob.glob(os.path.join(ROOT, "docs", "requirements", "*.md"))
                          + glob.glob(os.path.join(ROOT, "docs", "tasks", "*.md")))
        kinds = {"ない": [], "ある": [], "なし": []}
        for lid, why in direct.items():
            k = "なし" if lid not in live else ("ある" if lid in moved else "ない")
            kinds[k].append(f"- {lid}: {why}")
        out += ["### 設計書から直接読んだ行", "",
                f"実装・テストの根拠にした設計書の行 {len(direct)} 件（根拠は転記先が原則）", ""]
        if kinds["ない"]:
            out += ["**転記先にない**（転記の漏れか、設計書の置き場所の誤り。転記ツールか設計書を直す候補）", ""] + kinds["ない"] + [""]
        if kinds["ある"]:
            out += ["転記先にある（設計書を見なくてよかった）", ""] + kinds["ある"] + [""]
        if kinds["なし"]:
            out += ["**設計書にない行ID**（書き間違いか、消えた行）", ""] + kinds["なし"] + [""]

    # テストの結果・Lint
    res = surefire(surefire_dir)
    out += ["### テストと Lint", ""]
    if res:
        total, fail, err, skip, failed = res
        out.append(f"- テスト: {total} 件（失敗 {fail}・エラー {err}・飛ばした {skip}）")
        out += [f"  - 失敗: {n}" for n in failed[:20]]
    else:
        out.append("- テスト: 結果なし")
    if lint:
        out.append(f"- Lint: {'通過' if lint == 'ok' else '**失敗**'}")
    if ready:
        # ドラフトの間は警告だけの確かめ（PR の本文）を、レビュー準備完了のときの厳しさで流した結果
        out += ["", "### **レビュー準備完了にすると止まるもの**", "",
                "ドラフトの間は警告だけですが、このままでは「Ready for review」で Lint が止めます。作業を終える前に直してください。", ""]
        out += [f"- {r}" for r in ready]
        out.append("")

    # 変更したファイルと保護ファイル
    changed = [p for p in git("diff", "--name-only", f"{base}...HEAD").stdout.splitlines() if p]
    pats = protected_patterns(ROOT)
    touched = [p for p in changed if any(fnmatch.fnmatchcase(p, pat) for pat in pats)]
    out.append(f"- 変更したファイル: {len(changed)}")
    out.append(f"- 保護ファイルの変更: {'なし' if not touched else '**' + ', '.join(touched) + '**'}")
    q = quality(quality_dir)
    if q:
        out += ["", "### 単体のゲート（基準値は pom.xml の tazuna.*）", ""]
        for k in ("分岐カバレッジ", "ミューテーション"):
            if k in q:
                hit, total = q[k]
                rate = f"{hit * 100 // total}%" if total else "—"
                out.append(f"- {k}: {rate}（{hit}/{total}）" + ("　※ミューテーションスコア＝わざと壊したコードをテストが検出した割合" if k == "ミューテーション" else ""))
        if "セキュリティ" in q:
            sec = q["セキュリティ"]
            out.append(f"- セキュリティの指摘: {len(sec)} 件" if not sec else f"- セキュリティの指摘: **{len(sec)} 件**")
            out += [f"  - {b}" for b in sec[:20]]
    rew = rewritten_design_tests(base)
    if rew:
        out += ["", "### **設計由来のテストの書き換え**", "",
                "設計（要件・テスト仕様）を変えていないのに、テスト仕様の行から作ったテストを書き換えています。"
                "期待値を実装に合わせて直すと、テストは通っても設計どおりかは確かめなくなります。書き換えた理由を確かめてください。", ""]
        out += [f"- {p}: {', '.join(ids)}" for p, ids in rew]
    return "\n".join(out) + "\n"


# ---- 日次 ----

def untested_lines(root, reqs, refs, issues=False):
    """日次レポートの「テストのまだない要件」。issue もテストもない要件（作るものが見えていないもの）を先に出す。
    issues: [(番号, 題, 本文)]。False なら読みに行く（読めなければ None）"""
    tagless, none = untested_split(root, reqs, refs)
    if not tagless and not none:
        return ["- テストのまだない要件: なし"]
    if issues is False:
        import changes
        issues = changes.open_issues(root)
    labels = req_labels(root)
    linked = issues_for(tagless + none, labels, issues or [])
    name = lambda r: f"{r} {labels.get(r, '')}".strip()
    out = [f"- テストのまだない要件: {len(tagless) + len(none)} 件"]
    if issues is None:
        out.append("  - 開いている issue を読めませんでした。`python3 scripts/report/next.py` で issue の有無を確かめる")
    else:
        lost = [r for r in none if r not in linked]
        out.append(f"  - **issue もテストもない（作るものが見えていない）: {len(lost)} 件**"
                   + (" — `python3 scripts/report/next.py --issue REQ-xxxxx` で issue を作る" if lost else ""))
        out += [f"    - {name(r)}" for r in lost]
        with_issue = [r for r in none if r in linked]
        if with_issue:
            out.append(f"  - issue はある: " + "、".join(f"{r}（#{'・#'.join(map(str, linked[r]))}）" for r in with_issue))
    if tagless:
        out.append(f"  - 付け忘れの見込み（要件の設計書の行をテストかコードが指している。要件の @Tag を足す）: {', '.join(tagless)}")
    return out


def daily_report(branch, since):
    head = git("rev-parse", "-q", "--verify", branch + "^{commit}").stdout.strip()
    if not head:
        return f"## 日次レポート（{branch}）\n\nブランチ {branch} がありません。\n"
    old = git("rev-list", "-1", f"--before={since}", branch).stdout.strip()
    out = [f"## 日次レポート（{branch}）", "", f"- 対象: {head[:7]}（前回: {old[:7] if old else 'なし'}、{since} 以降）"]
    commits = git("log", "--oneline", "--no-merges", f"{old}..{head}" if old else head, "-n", "50").stdout.splitlines()
    out += [f"- コミット: {len(commits)} 件", ""]

    now_docs = doc_states(ROOT)
    now_reqs, _ = requirements(ROOT)
    now_refs = test_refs(ROOT)
    old_docs, old_reqs, old_refs = {}, {}, {}
    tmp = None
    if old and old != head:
        tmp = os.path.join(ROOT, ".git", "tazuna-report-old")
        git("worktree", "remove", "--force", tmp)
        if git("worktree", "add", "--detach", tmp, old).returncode == 0:
            old_docs, (old_reqs, _), old_refs = doc_states(tmp), requirements(tmp), test_refs(tmp)
    try:
        changes = [(i, now_docs[i][0], old_docs.get(i, ("", "（なし）"))[1], now_docs[i][1])
                   for i in sorted(now_docs) if old_docs.get(i, ("", "（なし）"))[1] != now_docs[i][1]]
        out += ["### 状態が変わった書類", ""]
        out += [f"- {i} {n}: {a} → {b}" for i, n, a, b in changes] or ["- なし"]
        new_reqs = sorted(set(now_reqs) - set(old_reqs))
        tested = sorted(r for r in now_reqs if r in now_refs and r not in old_refs)
        out += ["", "### 要件", "", f"- 新しく決まった要件: {', '.join(new_reqs) or 'なし'}",
                f"- テストありになった要件: {', '.join(tested) or 'なし'}",
                *untested_lines(ROOT, now_reqs, now_refs)]
        counts = {}
        for _, st in now_docs.values():
            counts[st] = counts.get(st, 0) + 1
        out += ["", "### 書類の状態（全体）", "", "- " + "・".join(f"{k} {v}" for k, v in sorted(counts.items())) if counts else "- 書類一覧なし"]
        # 誰が何を書いているか（開いている PR。設計書は書き始めたらドラフトの PR を出す決まり）
        import changes
        opened = changes.open_changes(ROOT)
        out += ["", "### 書いている・レビュー中の書類（開いている PR）", ""]
        if opened is None:
            out.append("- 開いている PR を読めませんでした")
        else:
            rows = []
            for inst, prs in sorted(changes.by_document(opened).items()):
                st, shown = changes.state_of(prs)
                rows.append(f"- {st}: {inst} {now_docs.get(inst, ('（新しい書類）',))[0]}（{shown}）")
            out += rows or ["- なし"]
        out += ["", "### コミット", ""] + [f"- {c}" for c in commits[:30]]
    finally:
        if tmp:
            git("worktree", "remove", "--force", tmp)
    return "\n".join(out) + "\n"


def _comment_bodies(path):
    import json
    try:
        data = json.loads(read(path) or "[]")
    except (OSError, ValueError):
        return []
    return [d if isinstance(d, str) else (d.get("body") or "") for d in data]


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("pr")
    p.add_argument("--base", required=True)
    p.add_argument("--body-file")
    p.add_argument("--surefire")
    p.add_argument("--lint", choices=["ok", "ng"])
    p.add_argument("--quality")
    p.add_argument("--ready-check", help="ドラフトの PR を、レビュー準備完了のときの厳しさで確かめた結果（1行1件。空ならなし）")
    p.add_argument("--comments-file", help="PR のコメント（JSON の配列。各要素は文字列か body を持つ辞書）。対応・未対応の行を本文に足す")
    p = sub.add_parser("body", help="PR の本文にコメントの対応・未対応の行を足して出す（Lint に渡す本文を作る）")
    p.add_argument("--body-file", required=True)
    p.add_argument("--comments-file", required=True)
    p = sub.add_parser("daily")
    p.add_argument("--branch", required=True)
    p.add_argument("--since", default="24 hours ago")
    a = ap.parse_args()
    if a.cmd == "body":
        sys.stdout.write(with_comments(read(a.body_file), _comment_bodies(a.comments_file)))
        return 0
    if a.cmd == "pr":
        body = read(a.body_file) if a.body_file else os.environ.get("TAZUNA_PR_BODY", "")
        if getattr(a, "comments_file", None):
            body = with_comments(body, _comment_bodies(a.comments_file))
        ready = None
        if a.ready_check and os.path.isfile(a.ready_check):
            with open(a.ready_check, encoding="utf-8") as f:
                ready = [ln.strip() for ln in f if ln.strip()]
        sys.stdout.write(pr_report(a.base, body, a.surefire, a.lint, a.quality, ready))
    else:
        sys.stdout.write(daily_report(a.branch, a.since))


if __name__ == "__main__":
    main()
