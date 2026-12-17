"""PR の本文の書き方と、PR の分け方を確かめる（COMMON-014）。PR の中（TAZUNA_IS_PR=1）でだけ見る。

  - 「未対応: 行ID（理由）」の理由から行き先（未決・土台・運用・試験・機能）が読めない行はエラー
    （名前だけの理由、理由なし）。行き先が分からない行は、誰にも拾われずに残る。ドラフトの PR では警告
  - 行き先が、拾われないまま消える形もエラー（案内役がいなくても出口まで眠らせない）
    - この PR が閉じる issue（Fixes #n など）の番号: マージで issue が閉じ、行が片付いたように見える
    - 「機能の範囲」の機能が ID 設計で見つからない: どの機能の issue の下書きにも運ばれない
    - 「機能の範囲」の機能の実装の issue をもう作ってある（issue の題が REQ-nnnnn で始まる。この PR の対象要件も含む）:
      回された行は issue の下書きを作るときに運ぶので、作り終えた機能には運ばれない。issue の題は GitHub から読む
      （TAZUNA_ISSUE_TITLES_FILE に JSON の配列を置けばそれを読む。どちらもなければこの確認はしない）
  - 同じ PR で設計書（docs/design/）と実装（src/）の両方を変えたら警告。設計の変更は設計の PR に分け、
    転記を通してから実装の根拠にする（実装の PR が見つけた設計の穴は、設計の PR で直す）

本文は TAZUNA_PR_BODY（CI がコメントの「対応」「未対応」の行も足して渡す）。比べる元は DESIGN_BASE_REF。
"""
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "report"))
sys.path.insert(0, os.path.join(HERE, "..", "..", "design"))
import catalog  # noqa: E402
import report  # noqa: E402

RULE = "COMMON-014"
# 指示文・テンプレートの見本の文字がそのまま理由に残っている（行き先が読めたように見えても、実際の行き先ではない）
PLACEHOLDER = re.compile(r"機能名の範囲|行き先[:：]\s*機能名|（理由）|行ID（|<[^>]*(?:理由|行き先|機能名)[^>]*>")
REF = ".github/skills/base-task-workflow/SKILL.md（未対応の書き方・設計の変更）"
# GitHub・GitLab が PR のマージで閉じる issue の書き方（Fixes #12、Closes owner/repo#12 など）
CLOSES = re.compile(r"\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?)\b:?\s+(?:[\w.-]+/[\w.-]+)?#(\d+)", re.I)
# AI の利用記録（デジタル庁 AI駆動開発実践ガイドブック 1.4.3）。ツールとモデルを PR に残す
AI_LINE = re.compile(r"^使ったAI\s*[:：][ \t]*(.*)$", re.M)
HOW = "回し先は、その決まりを作る機能を ID 設計（docs/design/ID設計.md の書類一覧と機能）で確かめて決める"


def ai_record(body):
    """使った AI の行がなければ、問題の説明を返す。HTML のコメントの中は見ない"""
    text = re.sub(r"<!--.*?-->", "", body, flags=re.S)
    m = AI_LINE.search(text)
    if not m:
        return "「使ったAI:」の行がありません"
    value = m.group(1).strip()
    if not value:
        return "「使ったAI:」が空です"
    if value.startswith("なし"):
        return None
    if not re.search(r"モデル\s*[:：]\s*\S", value):
        return f"「使ったAI: {value}」にモデルがありません（モデルが分からなければ「モデル: 不明」）"
    return None


def issue_titles():
    """issue の題（PR は除く）。読めなければ None"""
    path = os.environ.get("TAZUNA_ISSUE_TITLES_FILE")
    if path:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    repo = os.environ.get("GITHUB_REPOSITORY")
    if not repo or not os.environ.get("GH_TOKEN"):
        return None
    try:
        out = subprocess.run(["gh", "api", "--paginate", f"repos/{repo}/issues?state=all&per_page=100",
                              "--jq", ".[] | select(.pull_request | not) | .title"],
                             capture_output=True, text=True, check=True, timeout=60).stdout
    except (subprocess.CalledProcessError, FileNotFoundError, subprocess.TimeoutExpired):
        return None
    return out.splitlines()


def started_functions(cat, body, titles):
    """実装の issue（題が REQ-nnnnn で始まる）か、この PR の対象要件がある機能"""
    reqs = set()
    for t in titles or []:
        head = re.match(r"\s*((?:REQ-\d{5}\S*\s*)+)", t)
        reqs |= set(report.REQ_RE.findall(head.group(1))) if head else set()
    for line in report.body_lines(body, "対象要件"):
        reqs |= set(report.REQ_RE.findall(line))
    return {cat.function_of(f"S-{r[4:6]}-{r[6:9]}") for r in reqs} - {None}


def name_of(cat, center):
    return f"{center} {((cat.instances.get(center) or {}).get('名前') or '').strip()}".strip()


def lost(lid, reason, cat, closes, started):
    """行き先が書いてあっても、拾われないまま消える理由。問題なければ None"""
    own = sorted(set(re.findall(r"#(\d+)", reason)) & closes, key=int)
    if own:
        return (f"未対応 {lid} の理由「{reason}」の #{own[0]} は、この PR がマージで閉じる issue です",
                "閉じた issue の番号を書いた行は片付いたように見え、誰も作らないまま単体工程の出口まで残ります",
                f"この PR で作る。分けた続きの issue があるならその番号（#n）、なければ行き先（「（予約登録の機能の範囲）」など）を書く。{HOW}")
    if cat is None or report.unhandled_kind(reason) != "機能" or re.search(r"#\d+", reason):
        return None
    centers = cat.functions_named(reason)
    if not centers:
        return (f"未対応 {lid} の理由「{reason}」の機能が、ID 設計に見つかりません",
                "見つからない機能に回した行は、どの機能の issue の下書きにも運ばれず、単体工程の出口まで残ります",
                f"ID 設計の名前・書類実体ID・画面やジョブのID で書く。例「（社内向けリストの作成（J150）の機能の範囲）」「（S-22-015 の範囲）」。{HOW}")
    begun = sorted(centers & started)
    if begun:
        names = "・".join(name_of(cat, c) for c in begun)
        return (f"未対応 {lid} の理由「{reason}」の回し先（{names}）は、実装の issue をもう作ってあります",
                "機能の名前で回した行は、その機能の issue の下書きを作るときに運ばれます。作り終えた機能には運ばれず、単体工程の出口まで残ります",
                f"この PR で作るか、その機能の issue（分けた続きの issue、なければ直しの issue を立てる）の番号（#n）を書く。{HOW}")
    return None


def changed(root, base):
    try:
        out = subprocess.run(["git", "-C", root, "-c", "core.quotepath=off", "diff", "--name-only", f"{base}...HEAD"],
                             capture_output=True, text=True, check=True).stdout
    except (subprocess.CalledProcessError, FileNotFoundError):
        return []
    return out.splitlines()


def main(root):
    if os.environ.get("TAZUNA_IS_PR") != "1":
        return 0
    draft = os.environ.get("TAZUNA_PR_DRAFT", "").lower() in ("1", "true")
    body = os.environ.get("TAZUNA_PR_BODY", "")
    closes = set(CLOSES.findall(body))
    folder = os.path.join(root, "docs", "design")
    cat = catalog.load(folder) if os.path.isfile(os.path.join(folder, catalog.SNAPSHOT)) else None
    titles = issue_titles() if cat else None
    started = started_functions(cat, body, titles) if cat and titles is not None else set()
    errors = 0
    for lid, reason in sorted(report.unhandled(body).items()):
        placeholder = PLACEHOLDER.search(reason)
        if not placeholder and (report.unhandled_kind(reason) != "その他" or re.search(r"#\d+", reason)):
            gone = lost(lid, reason, cat, closes, started)
            if not gone:
                continue
            what, why, fix = gone
            if draft:
                print(f"WARN  [{RULE}] PR の本文 : {what}（レビューを頼む前に直す）", file=sys.stderr)
                continue
            errors += 1
            print(f"ERROR [{RULE}] PR の本文\n  内容: {what}\n  理由: {why}\n  修正: {fix}\n  参照: {REF}", file=sys.stderr)
            continue
        what = (f"未対応 {lid} の理由「{reason}」に、見本の文字「{placeholder.group(0)}」がそのまま残っています" if placeholder
                else f"未対応 {lid} の理由「{reason}」から、行き先（未決・土台・運用・試験・機能）が読めません")
        if draft:
            print(f"WARN  [{RULE}] PR の本文 : {what}（レビューを頼む前に直す）", file=sys.stderr)
            continue
        errors += 1
        print(f"ERROR [{RULE}] PR の本文\n"
              f"  内容: {what}\n"
              f"  理由: 行き先が分からない未対応は、案内役のレポートでも拾う先が決まらず、誰もやらないまま残ります\n"
              f"  修正: 理由に行き先を書く。例「未対応: {lid}（予約登録の機能の範囲）」「（土台の範囲）」「（基盤・運用の範囲）」"
              f"「（結合試験へ引き渡し）」「（未決）」、または issue 番号（#n）。{HOW}\n"
              f"  参照: {REF}", file=sys.stderr)
    ai = ai_record(body)
    if ai:
        if draft:
            print(f"WARN  [{RULE}] PR の本文 : {ai}（レビューを頼む前に直す）", file=sys.stderr)
        else:
            errors += 1
            print(f"ERROR [{RULE}] PR の本文\n  内容: {ai}\n"
                  "  理由: 問題が起きたときにどの AI が作ったものかをたどり、モデルごとの出来を比べるため（デジタル庁 AI駆動開発実践ガイドブック 1.4.3 の利用記録）\n"
                  "  修正: 本文に「使ったAI: GitHub Copilot cloud agent（モデル: Claude Sonnet 4.5）」の形で1行書く。モデルが分からなければ（モデル: 不明）、AI を使っていなければ「使ったAI: なし」\n"
                  "  参照: .github/pull_request_template.md（使った AI）", file=sys.stderr)
    base = os.environ.get("DESIGN_BASE_REF", "")
    if base:
        files = changed(root, base)
        design = [f for f in files if f.startswith("docs/design/")]
        src = [f for f in files if f.startswith("src/")]
        if design and src:
            print(f"WARN  [{RULE}] {design[0]} : 同じ PR で設計書（{len(design)} ファイル）と実装（{len(src)} ファイル）を変えています。"
                  "設計の変更は設計の PR に分け、転記を通してから実装の根拠にしてください（参照: " + REF + "）", file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else os.environ.get("TAZUNA_ROOT", os.getcwd())))
