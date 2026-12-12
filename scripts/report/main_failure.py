"""main などへの push で CI が落ちたときの issue の本文を作る（.github/workflows/verify.yml の main-failure、GitLab の main-failure）。

1行目がタイトル、2行目が空行、3行目から本文。

  - 単体テストが落ちた（surefire に failure・error がある）→ デグレ。すぐ直す（原因の PR を戻すか、直しの PR を最優先）
  - ミューテーションの下限割れ（テストは通っている）→ テストが弱い。生き残った変異の一覧から、テストを足す
  - ハーネス（Lint）が落ちた → Lint の出力を見て直す

    python3 scripts/report/main_failure.py --harness failure --build success --run-url URL --branch main --sha SHA \
        --surefire surefire-reports --quality quality-reports
"""
import argparse
import glob
import os
import sys
import xml.etree.ElementTree as ET

MAX_ROWS = 30


def failed_tests(folder):
    """[(クラス, テスト名, 先頭の1行)]"""
    out = []
    for p in sorted(glob.glob(os.path.join(folder or "", "**", "TEST-*.xml"), recursive=True)):
        try:
            root = ET.parse(p).getroot()
        except (ET.ParseError, OSError):
            continue
        for tc in root.iter("testcase"):
            for kind in ("failure", "error"):
                el = tc.find(kind)
                if el is not None:
                    msg = (el.get("message") or el.get("type") or "").strip().splitlines()
                    out.append((tc.get("classname", ""), tc.get("name", ""), (msg[0] if msg else "")[:160]))
    return out


def survived(folder):
    """(生き残った変異 [(クラス, 行, 変異の種類, 説明, 状態)], 全数, 検出数)"""
    paths = glob.glob(os.path.join(folder or "", "**", "mutations.xml"), recursive=True)
    rows, total, killed = [], 0, 0
    for p in paths:
        try:
            root = ET.parse(p).getroot()
        except (ET.ParseError, OSError):
            continue
        for m in root.iter("mutation"):
            total += 1
            status = m.get("status", "")
            if m.get("detected") == "true":
                killed += 1
            elif status in ("SURVIVED", "NO_COVERAGE"):
                rows.append((m.findtext("mutatedClass", ""), m.findtext("lineNumber", ""),
                             (m.findtext("mutator", "") or "").rsplit(".", 1)[-1], m.findtext("description", ""), status))
    return rows, total, killed


def build(a):
    tests = failed_tests(a.surefire)
    rows, total, killed = survived(a.quality)
    kinds = []
    if a.harness == "failure":
        kinds.append("ハーネス（Lint・hooks）")
    if tests:
        kinds.append("単体テスト（デグレ）")
    elif a.build == "failure" and rows:
        kinds.append("ミューテーション（テストが弱い）")
    elif a.build == "failure":
        kinds.append("ビルドとテスト（原因は実行の記録で確かめる）")
    title = f"【main の失敗】{a.branch} {a.sha[:7]}: " + "・".join(kinds or ["CI"])
    out = [title, "",
           f"`{a.branch}` への push（{a.sha[:7]}）で CI が落ちました。実行の記録: {a.run_url}", "",
           "## 種類と急ぎ", ""]
    if tests:
        out += ["- **単体テストが落ちた（デグレ）**：PR では通っていたのに main で落ちた（別々の PR が両方マージされて初めてぶつかった など）。"
                "**すぐ直す**。原因の PR を戻すか、直しの PR を最優先で出す。直すまでは、ほかの PR も Update branch で同じように落ちる。", "",
                "| テストのクラス | テスト | 先頭の1行 |", "| --- | --- | --- |",
                *[f"| {c} | {n} | {m.replace('|', '／')} |" for c, n, m in tests[:MAX_ROWS]], ""]
        if len(tests) > MAX_ROWS:
            out += [f"…ほか {len(tests) - MAX_ROWS} 件", ""]
    elif a.build == "failure" and rows:
        score = f"{killed * 100 // total}%（{killed}/{total}）" if total else "不明"
        out += ["- **ミューテーションの下限割れ（テストが弱い）**：コードは動いている。わざと壊したコードをテストが見逃した。"
                "急ぎではない。戻さず、下の一覧の行を確かめるテストを足す（この issue を Copilot に割り当ててよい）。", "",
                f"ミューテーションスコア: {score}", "",
                "| クラス | 行 | 変異 | 説明 | 状態 |", "| --- | --- | --- | --- | --- |",
                *[f"| {c} | {l} | {k} | {d.replace('|', '／')} | {s} |" for c, l, k, d, s in rows[:MAX_ROWS]], ""]
        if len(rows) > MAX_ROWS:
            out += [f"…ほか {len(rows) - MAX_ROWS} 件（target/pit-reports/ の HTML で全部見られる）", ""]
    elif a.build == "failure":
        out += ["- **ビルドとテスト**：テストの失敗も生き残った変異も読めなかった（コンパイル・SpotBugs・カバレッジなど）。実行の記録を見て直す。", ""]
    if a.harness == "failure":
        out += ["- **ハーネス（Lint・hooks）**：実行の記録の Lint の出力（ERROR の行の「修正」）を見て直す。", ""]
    out += ["## 直し方", "",
            "- 直す PR の本文に `対象要件: なし` と、この issue の番号（`Fixes #n`）を書く。",
            "- 同じ種類の失敗が続くなら、harness/rule-log.md に記録して防ぐ層を決める。", ""]
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--harness", default="success")
    ap.add_argument("--build", default="success")
    ap.add_argument("--run-url", default="")
    ap.add_argument("--branch", default="main")
    ap.add_argument("--sha", default="")
    ap.add_argument("--surefire", default="surefire-reports")
    ap.add_argument("--quality", default="quality-reports")
    sys.stdout.write(build(ap.parse_args()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
