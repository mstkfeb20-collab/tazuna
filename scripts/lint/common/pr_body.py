"""PR の本文の書き方と、PR の分け方を確かめる（COMMON-014）。PR の中（TAZUNA_IS_PR=1）でだけ見る。

  - 「未対応: 行ID（理由）」の理由から行き先（未決・土台・運用・試験・機能）が読めない行はエラー
    （名前だけの理由、理由なし）。行き先が分からない行は、誰にも拾われずに残る。ドラフトの PR では警告
  - 同じ PR で設計書（docs/design/）と実装（src/）の両方を変えたら警告。設計の変更は設計の PR に分け、
    転記を通してから実装の根拠にする（実装の PR が見つけた設計の穴は、設計の PR で直す）

本文は TAZUNA_PR_BODY（CI がコメントの「対応」「未対応」の行も足して渡す）。比べる元は DESIGN_BASE_REF。
"""
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "report"))
import report  # noqa: E402

RULE = "COMMON-014"
# 指示文・テンプレートの見本の文字がそのまま理由に残っている（行き先が読めたように見えても、実際の行き先ではない）
PLACEHOLDER = re.compile(r"機能名の範囲|行き先[:：]\s*機能名|（理由）|行ID（|<[^>]*(?:理由|行き先|機能名)[^>]*>")
REF = ".github/skills/base-task-workflow/SKILL.md（未対応の書き方・設計の変更）"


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
    errors = 0
    for lid, reason in sorted(report.unhandled(body).items()):
        placeholder = PLACEHOLDER.search(reason)
        if not placeholder and (report.unhandled_kind(reason) != "その他" or re.search(r"#\d+", reason)):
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
              f"「（結合試験へ引き渡し）」「（未決）」、または issue 番号（#n）\n"
              f"  参照: {REF}", file=sys.stderr)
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
