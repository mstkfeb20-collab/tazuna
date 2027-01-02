"""次に何をすればよいかを出す（読むだけで、何も書き換えない）。

    python3 scripts/report/next.py                 # 今の段階と、次にやること（優先順）
    python3 scripts/report/next.py --local          # GitHub・GitLab を見ない（PR・MR・issue・CI を飛ばす）
    python3 scripts/report/next.py --issue REQ-22002  # その要件を実装する issue の下書き

ローカル（設計書・転記・要件・テスト）と GitHub または GitLab（開いている PR・MR・issue・CI）を読み、
止まっているものから順に「誰が・何を・どうやって」を並べる。案内役のスキル（base-navigator）がこれを使って答える。

GitHub か GitLab かは、環境変数 TAZUNA_PLATFORM、git の設定 tazuna.platform（git config tazuna.platform gitlab）、
CI の環境、origin の URL の順で決める。社内の GitLab で URL に gitlab が入らないときは、git の設定で決めておく。
GitLab では gitlab.py が TAZUNA_GITLAB_TOKEN（なければ GITLAB_TOKEN）で読む。
"""
import argparse
import datetime
import glob
import json
import os
import re
import urllib.parse
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "design"))
import catalog  # noqa: E402
import gitlab  # noqa: E402
import changes  # noqa: E402
import report  # noqa: E402
import owners  # noqa: E402

ROOT = report.ROOT
DESIGN = os.path.join(ROOT, "docs", "design")
REQ_RE = re.compile(r"REQ-\d+")


class Todo:
    def __init__(self, rank, who, what, why, how):
        self.rank, self.who, self.what, self.why, self.how = rank, who, what, why, how


def gh(path):
    """GitHub の REST API（gh が使えなければ None）"""
    try:
        r = subprocess.run(["gh", "api", "--paginate", path], capture_output=True, text=True, cwd=ROOT, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if r.returncode != 0:
        return None
    text = r.stdout.strip().replace("][", ",")  # --paginate は配列を続けて出す
    try:
        return json.loads(text) if text else []
    except json.JSONDecodeError:
        return None


def platform():
    return changes.platform(ROOT)


# ---- 立ち上げ（テンプレートから作った直後） ----

def repo_name():
    url = gitlab._origin(ROOT).rstrip("/")
    name = re.split(r"[/:]", url)[-1] if url else ""
    return name[:-4] if name.endswith(".git") else name


def setup_state():
    """README の「新しいプロジェクトを始める」のうち、ファイルを見て分かるものが済んでいるか。tazuna 本体では何も出さない"""
    todos = []
    if os.path.isdir(os.path.join(ROOT, "_tazuna")):
        if repo_name().lower() in ("", "tazuna"):
            return todos  # tazuna 本体
        todos.append(Todo(-4, "案件リーダー", "tazuna 本体専用のフォルダ _tazuna/ を消す",
                          "このフォルダがあると、hooks が型のファイル（base スキル・共通 Lint・hooks・CI）の編集を許します",
                          "git rm -r _tazuna してコミットする（README「新しいプロジェクトを始める」の 2）"))

    def has(rel, text):
        try:
            return text in report.read(os.path.join(ROOT, rel))
        except OSError:
            return False
    if has(".github/CODEOWNERS", "@your-org") or has(".gitlab/CODEOWNERS", "@your-org"):
        todos.append(Todo(-3, "案件リーダー", "CODEOWNERS の承認者を実際のチームにする",
                          "@your-org のままでは、設計書・要件・型の変更を誰が承認するかが決まりません",
                          "CODEOWNERS の @your-org/... を実際のチーム（GitLab ならグループ）に置き換える（README の 3）"))
    if has("AGENTS.md", "[プロジェクト名]"):
        todos.append(Todo(-2, "案件リーダー", "AGENTS.md をこの案件のものにする",
                          "プロジェクト名とコマンドが見本のままです。エージェントが毎回読むファイルです",
                          "AGENTS.md の [ ] の部分を書き換える（60行以内）。pom.xml・src/ のパッケージ名も合わせる（README の 3）"))
    if has("docs/requirements/reservation.md", "見本"):
        todos.append(Todo(-1, "社員", "見本の要件・不変条件・用語を消す",
                          "ツアー予約の見本（docs/requirements/reservation.md など）が残っていると、エージェントが案件の要件と取り違えます",
                          "docs/requirements/reservation.md と docs/domain/ の見本の行を消す。要件は ID 設計から転記して作る（README の 3）"))
    return todos


# ---- PR・MR の質問（人の答えはコメントで受ける。本文は Copilot が書き換えるので人は編集しない） ----

QSEC_RE = re.compile(r"##[^\n]*判断してほしい[^\n]*\n(.*?)(?=\n## |\Z)", re.S)
# 行頭の「@copilot」は許す（Copilot の PR では、メンションしないと Copilot が動かない）。番号は「,」「、」区切り。
# 番号の後ろの答えの本文（「回答: 2 21日前は0%」の 21）は番号に含めない
ANSWER_RE = re.compile(r"^[ \t>]*(?:@copilot[ \t]+)?(回答|保留)[:：][ \t]*([0-9０-９]+(?:[ \t]*[,，、][ \t]*[0-9０-９]+)*)", re.M)


def open_questions(body, comments):
    """[(番号, 質問)]。番号は「判断してほしいこと」の節の質問の行の上からの順。
    人のコメントの「回答: 1, 3」「保留: 2」の行と、本文の（回答済み）（保留）で答えたものとする"""
    m = QSEC_RE.search(body or "")
    lines = [l.strip() for l in (m.group(1).splitlines() if m else [])
             if l.strip().startswith(("- ", "* ")) or re.match(r"\s*[0-9]+[.)．]", l)]
    done = set()
    for c in comments:
        for _, nums in ANSWER_RE.findall(c):
            nums = nums.translate(str.maketrans("０１２３４５６７８９", "0123456789"))
            done |= {int(x) for x in re.findall(r"\d+", nums)}
    return [(k, re.sub(r"^(?:[-*]|[0-9]+[.)．])\s*", "", l)) for k, l in enumerate(lines, 1)
            if k not in done and not re.search(r"（(回答済み|保留)）", l)]


def question_todo(kind, n, qs, how_more):
    shown = "／".join(f"{k}. {q}" for k, q in qs[:3]) + ("…" if len(qs) > 3 else "")
    return Todo(10, "社員", f"{kind} の質問に答える（{len(qs)} 件）",
                "設計書の穴や、業務で決めることが質問として出ています: " + shown,
                f"答えを決めたら、{kind} のコメントに「回答: 1」（いくつかなら「回答: 1, 3」、今は決められないものは「保留: 2」）の行を書く。"
                "本文は編集しない（Copilot が本文を書き換えなくなる）\n" + how_more)


# ---- 不具合（結合・総合テストなど、このリポジトリの外で見つかったものの戻り口） ----

BUG_CAUSES = ("設計", "転記", "実装", "ハーネス")


def is_bug(issue):
    labels = [l if isinstance(l, str) else l.get("name", "") for l in issue.get("labels") or []]
    return "不具合" in labels or (issue.get("title") or "").startswith("【不具合】")


def bug_todos(issue, num, body, assigned, pr, fixing=""):
    """原因区分ごとに、誰が何をするか。fixing: この不具合の番号を書いた、開いている PR（例「PR #19」）"""
    m = re.search(r"^[ \t]*原因区分[:：][ \t]*(\S*)", body or "", re.M)
    cause = next((c for c in BUG_CAUSES if m and m.group(1).startswith(c)), None)
    title = issue.get("title") or ""
    if cause is None:
        return [Todo(7, "社員", f"不具合 #{num} の原因を切り分ける", title,
                     f"案内役に「不具合 #{num} を切り分けて」と頼むと、根拠の行 ID から設計書・転記先・テストを読み、"
                     "どこで食い違ったかの候補を出す。決めたら issue の「原因区分:」を 設計・転記・実装・ハーネス のどれかにする")]
    if cause == "設計" and fixing:
        return [Todo(8, "社員", f"不具合 #{num} の設計書の修正（{fixing}）を進める", title,
                     f"{fixing} の案内（点検・レビュー）に従ってマージし、転記する。転記で変わった要件と、確かめるテスト仕様の行 ID を "
                     f"issue #{num} に書いてから、実装を割り当てる")]
    if cause == "設計":
        return [Todo(8, "社員", f"不具合 #{num} の設計書を直す", title,
                     "設計書を直して PR でレビューし、転記する。転記で変わった要件を実装する issue を作り、この不具合の番号を書く")]
    if cause == "転記":
        return [Todo(8, "標準化チーム", f"不具合 #{num} の転記ツールを直す", title,
                     "設計書の行が転記先にどう入るべきだったかを issue に書いて tazuna に修正を依頼する。直るまでは、PR に「設計書から: 行ID（理由）」で書いて進める")]
    if cause == "ハーネス":
        return [Todo(8, "案件リーダー", f"不具合 #{num} をハーネスの不具合として渡す", title,
                     "harness/rule-log.md に1行書き、再現の手順をまとめて標準化チームに渡す（案件の中では直さない）")]
    if assigned:
        return []  # 実装の誤りで、もう誰かが作業している
    return [Todo(9, "社員", f"不具合 #{num} の修正を割り当てる", title,
                 f"issue に直す要件（REQ-xxxxx）と、確かめるテスト仕様の行 ID を書いてから、{pr}")]


# ---- ローカル ----

def review_todos(prs):
    """設計書の点検の記録（整合: docs/review/設計書の点検/<ブランチ名>.tsv、技術: docs/review/技術の点検/<ブランチ名>.tsv。
    全体・過去・前の形の記録の閉じていない行も数える）から、
    人のレビューの前に片付けることを出す。prs: 開いている PR（--local では None。このときは手元の記録だけを見る）"""
    sys.path.insert(0, os.path.join(HERE, "..", "design"))
    import review_record  # noqa: E402
    out, blocked = [], set()

    def todo(where, rows, k, rank=49):
        q = sum(1 for r in rows if r["種別"] == "質問")
        b = len(rows) - q
        parts = ([f"質問 {q} 件を issue にする"] if q else []) + ([f"止める種別 {b} 件を直すか理由を書く"] if b else [])
        how = []
        if q:
            how.append("質問の行ごとに、人に答えてもらう。答えたら決定の記録（docs/design/decisions.md）に行を足し、記録の「扱い」の列に"
                       f" 決定: DR-xxxx と書く。すぐ決まらなければ、スキル {k['skill']} の下書きで issue（ラベル「業務の決定」）を作り、"
                       "「扱い」の列に issue: #番号 と書く")
        if b:
            wrong = sum(1 for r in rows if r["種別"] != "質問" and "影響: 実装が誤る" in r["指摘"])
            how.append(f"止める種別（{'・'.join(k['blocking'])}）は、根本の原因で束ねて共通の書類で一度に直し、点検し直す（1回まで）か、"
                       "直さないなら「扱い」に「受け入れる: 理由（決めた人・日付）」か「後で決める: #issue（関門: 設計工程の出口・実装の前・結合試験の前）」と書く。"
                       "点検し直しの後に直したものは、人が OK した例外の差分の確かめか人の確かめで「直した: コミット」にする（harness/how-to-develop.md「点検し直しの後に直すとき」）"
                       + ("（技術の判断は案件リーダー）" if k["agent"] == "tech-check" else ""))
            how.append(f"打ち切りの基準: 「影響: 実装が誤る」の指摘が {wrong} 件。"
                       + ("0 件なので、残りは直しに戻さず、受け入れる・後で決める・試験へ にして打ち切ってよい（harness/how-to-develop.md「点検を打ち切る」）"
                          if not wrong else "これが 0 件になるまでは打ち切らない（別々の実装が別々の前提で作ってしまう）"))
        how.append("記録をコミットしてから、ドラフトを外してレビューを頼む（それまで PR の CI は COMMON-011 で止まる）")
        out.append(Todo(rank, "書き手", f"{where}{k['name']}の{'・'.join(parts)}",
                        "点検で見つかった決めごとと問題を、人のレビューの前に片付けます。ドラフトのままでは CI は警告だけなので、気づかずにレビューへ進みがちです",
                        "\n".join(how)))

    props = review_record.pending_proposals(DESIGN) if catalog.design_files(DESIGN) else []
    if props:  # 手元（今のブランチ）の設計書
        per = {}
        for lid, _, _ in props:
            per[lid.split("/")[0]] = per.get(lid.split("/")[0], 0) + 1
        names = catalog.design_files(DESIGN)
        shown = "、".join(f"{names.get(i, i).removesuffix('.md')} {n}" for i, n in sorted(per.items())[:8]) + ("…" if len(per) > 8 else "")
        out.append(Todo(48, "社員", f"設計書の（案）{len(props)} 行を確かめる",
                        f"AI が仮に置いた業務の判断で、人がまだ確かめていません（書類ごとの行数: {shown}）。"
                        "（案）のままの行は決定として転記されず（未決になる）、レビューにも進めません（COMMON-011）。"
                        "（案）の残る機能には、実装の issue を勧めません",
                        ("書類一覧に「確認する人」があるので、python3 scripts/design/owners.py proposals --apply [--due YYYY-MM-DD] で、"
                         "確認する人ごとの【業務の確認】の issue に割り当てる（答えはその issue に書いてもらい、設計の相棒が設計書に入れる）。"
                         if owners.sharing(owners.owners(DESIGN)) else "")
                        + "開いている設計の PR があれば、その PR のコメントで答える（回答: n・保留: n）。"
                        "なければ、単位を決めて設計の相棒に「（案）を確かめる PR」を頼む（issue を相棒に割り当てる。手元ならチャット）。"
                        "単位は、共通の書類（方式・コード定義・データモデルなど）を先に、そのあと機能ごと（処理・画面・テスト仕様を1本）に、"
                        "ほかの機能から使われる機能から（harness/how-to-develop.md の「土台 → 不足を足す → 仕上げる」）。"
                        "業務として正しければ「（案）」を外す。違えば書き直す。決まっていなければ保留にして質問（issue）にする"))
    lost = owners.missing(owners.owners(DESIGN)) if os.path.isfile(os.path.join(DESIGN, catalog.SNAPSHOT)) else []
    if lost:
        names = catalog.load(DESIGN).instances
        out.append(Todo(12, "案件リーダー", f"確認する人が決まっていない書類 {len(lost)} 件に担当を決める",
                        "分担しているのに、この書類の（案）は誰にも回りません（"
                        + "、".join(f"{i} {names[i].get('名前', '')}" for i in lost[:8]) + ("…" if len(lost) > 8 else "") + "）",
                        "ID設計.xlsx の書類一覧の「確認する人」にアカウントを書く（機能の書類は、同じ機能の処理設計書に書けば引き継ぐ）。"
                        "export して PR でマージし、owners.py proposals --apply をやり直す"))
    loose = [r for r in catalog.undecided_lines(DESIGN) if not r[3]] if catalog.design_files(DESIGN) else []
    if loose:
        docs = sorted({lid.split("/")[0] for lid, _, _, _ in loose})
        out.append(Todo(48, "設計の相棒", f"issue に結んでいない未決の行 {len(loose)} 行を片付ける（まとまりと進め方の案を出す）",
                        f"設計書に「未決」「要確認」などが残り、どこにも結ばれていません（{'・'.join(docs[:6])}{'…' if len(docs) > 6 else ''}）。"
                        "転記では【一部未決】として運ばれ、実装できません。設計工程の出口も通りません",
                        "設計の相棒に「未決の行を片付けて」と頼む。相棒は `python3 scripts/design/undecided.py` の一覧をまとまりに分け、"
                        "進め方の案（順番・前提）と、まとまりごとの片付け方（業務の判断は（案）か【業務の決定】の issue、技術は自分で決める、"
                        "後の工程は「（後で決める: #n）」）を PR かコメントで出す。人は業務の判断だけに答える"))
    carried = review_record.impl_items(ROOT)
    if carried:
        n = sum(len(v) for v in carried.values())
        out.append(Todo(70, "設計の相棒", f"点検で「実装へ」にした場面 {n} 件を、次に設計書を直すときテスト仕様に書き戻す",
                        "今は転記で行に添えているだけで、テスト仕様にはありません。次の点検でも確かめられず、行が変わると場面が消えます"
                        "（" + "・".join(sorted(carried)[:5]) + ("…" if len(carried) > 5 else "") + "）",
                        "次に設計の PR を出すとき、相棒に「実装へにした場面をテスト仕様に書き戻して」と頼む。書き戻したら、点検の記録の"
                        "扱いを「書き戻した: 行ID」にする（転記で添えるのをやめる）。実装の担当は、それまでは添えてある場面をテストで確かめる"))
    impl = review_record.implemented_lines(DESIGN) if catalog.design_files(DESIGN) else []
    if impl:
        sample = "、".join(lid for lid, _, _ in impl[:5]) + ("…" if len(impl) > 5 else "")
        out.append(Todo(49, "社員", f"「（実装）」と言い切った {len(impl)} 行を抜き取りで確かめる",
                        "業務の判断が要る見出しの中で、相棒が「変えても業務の結果は変わらない」と言い切った行です（例: " + sample + "）。"
                        "（実装）の行は人に確かめないまま決定として転記されます",
                        "数行を選んで、値や選択を変えたときにお客様・社内の人・お金・期限・範囲・人の作業が変わらないかを見る。"
                        "変わるなら PR のコメントで「（案）に戻す: 行ID」と書く。"
                        "どれも実装の話なら、その見出しを型で技術に寄せる候補として harness/rule-log.md に書く"))
    has_design = bool(catalog.design_files(DESIGN))
    if prs is None:
        branch = review_record.current_branch(ROOT)
        base = review_record.default_base(ROOT)
        touched = review_record.changed_records(ROOT, base)
        seen = False
        for kind, k in review_record.KINDS.items():
            opt = " --kind 技術" if kind == "技術" else ""
            rec, exists = review_record.own_record(ROOT, kind, branch, base, touched)
            where = rec or f"{k['dir']}/<ブランチ名>.tsv"
            st = review_record.read_record(os.path.join(ROOT, rec))[0] if exists else None
            if st is None:
                if seen and has_design:  # 整合の点検はしたが、技術の点検がまだ
                    out.append(Todo(49, "書き手", f"{k['name']}をして記録を付ける",
                                    "処理・データの持ち方・方式が業務の決定を満たし、本番で動き続けるかを、書き手とは別の目で確かめます",
                                    f"点検役 {k['agent']} に頼む: {ask_checker(k['agent'])}。"
                                    f"点検役が begin{opt} で {where} を作って結果を保存し、python3 scripts/design/review_record.py stamp{opt} して、コミットする"))
            else:
                seen = True
                if has_design and not review_record.fresh(ROOT, DESIGN, st, base):
                    out.append(Todo(49, "書き手", "設計書を点検し直す" + ("（技術）" if kind == "技術" else ""),
                                    f"{k['name']}の記録（{rec}）の後に設計書が変わっています"
                                    + ("（この PR の変えた行か、その影響の範囲の行。main を取り込んで範囲の行が変わったときも）"
                                       if st["form"] == "range" else "。記録は点検したときの設計書に対するものです"),
                                    f"点検役 {k['agent']}（スキル {k['skill']}）で点検し直し、記録（{rec}）を書き直して "
                                    f"python3 scripts/design/review_record.py stamp{opt}。頼み方: {ask_checker(k['agent'])}\n"
                                    "点検し直しは1回まで。2回目でも残る指摘は直しに戻らず、根本の原因で束ねて人に返す（harness/how-to-develop.md の「点検の指摘を直す」）"))
            left = review_record.open_rows(review_record.all_rows(ROOT, kind), k["blocking"])
            if left:
                todo("", left, k)
        legacy = [k["legacy"] for k in review_record.KINDS.values() if os.path.isfile(os.path.join(ROOT, k["legacy"]))]
        if legacy:
            out.append(Todo(70, "案件リーダー", "点検の記録を PR ごとの置き場所に移す",
                            f"{'・'.join(legacy)} は前の形（1つのファイル）の記録です。複数人で並行して設計すると、記録のファイルがぶつかります"
                            "（今のままでも読みます）",
                            "python3 scripts/design/review_record.py migrate で docs/review/<種類>/過去.tsv に移し、その変更だけの PR を出す。"
                            "以後の点検は docs/review/<種類>/<ブランチ名>.tsv に付く（harness/how-to-develop.md の「点検の記録」）"))
        return out, blocked
    for p in prs:
        files = p.get("files") or []
        design = [f for f in files if INST_RE_FILE.match(f)]
        if not design:
            continue
        ref = p["ref"]
        for kind, k in review_record.KINDS.items():
            opt = " --kind 技術" if kind == "技術" else ""
            own = review_record.own_path(kind, p["branch"]) if p.get("branch") else f"{k['dir']}/<ブランチ名>.tsv"
            full = [f for f in files if review_record.is_full(f or "") and f.endswith(f"_{k['name']}.tsv")]
            rec = next((f for f in [own, k["legacy"]] + full if f in files), None)  # LEGACY: 前の形のファイル
            if rec is None:
                blocked.add(ref)
                out.append(Todo(19, "書き手", f"{ref}: " + ("設計書を点検して記録を付ける" if kind == "整合" else "技術の点検をして記録を付ける"),
                                f"設計書を変えた PR に、{k['name']}の記録（{own}）がありません。点検が済んでいることが、人のレビューを始める条件です",
                                f"点検役 {k['agent']}（スキル {k['skill']}）で点検し、begin{opt} で {own} を作って結果を保存し、"
                                f"python3 scripts/design/review_record.py stamp{opt}。記録を PR にコミットする\n"
                                f"頼み方: {ask_checker(k['agent'], p.get('branch', ''))}"))
                continue
            text = changes.read_file(ROOT, rec, p.get("sha", "")) if p.get("sha") else None
            if text is None:
                continue
            left = review_record.open_rows(review_record.parse(text)[1], k["blocking"])
            if left:
                blocked.add(ref)
                todo(f"{ref}: ", left, k, rank=19)
    return out, blocked


INST_RE_FILE = re.compile(r"^docs/design/(?:.*/)?S-\d{2}-\d{3}.*\.md$")


def ask_checker(agent, branch=""):
    """点検役の頼み方。書き手のセッションから呼ぶと別の目にならないので、新しいセッションで頼む"""
    on = f"{branch}（設計の PR のブランチ）" if branch else "設計の PR のブランチ"
    if platform() == "gitlab":
        return (f"手元の VS Code で {on} を開き、新しいチャットで {agent} を選んで頼む"
                "（設計の相棒と話したチャットの続きでは頼まない）")
    return (f"エージェントの画面（Agents）か issue から新しく頼み、エージェントに {agent}、ベースブランチに {on} を選ぶ。"
            "Copilot が出す記録の PR を、設計の PR のブランチにマージする。"
            "設計の PR に @copilot とコメントして頼まない（書き手のセッションが点検役を呼ぶことになり、別の目にならない）。"
            f"手元なら、新しいチャットで {agent} を選ぶ")


GATE_FILE = "harness/design-gate.txt"


def design_gate(root):
    """(関門の単位, 出口の記録)。ファイルや行がなければ（一括, ""）"""
    gate, exit_ = "一括", ""
    try:
        text = open(os.path.join(root, GATE_FILE), encoding="utf-8").read()
    except OSError:
        return gate, exit_
    for line in text.splitlines():
        m = re.match(r"^関門[:：]\s*(一括|機能ごと)\s*$", line)
        if m:
            gate = m.group(1)
        m = re.match(r"^出口[:：]\s*(\S.*?)\s*$", line)
        if m:
            exit_ = m.group(1)
    return gate, exit_


def deferred_to_exit():
    """点検の記録で「後で決める」の関門が設計工程の出口の issue 番号（整合・技術の両方）"""
    sys.path.insert(0, os.path.join(HERE, "..", "design"))
    import review_record  # noqa: E402
    out = set()
    for kind in review_record.KINDS:
        out |= {n for n, g, _ in review_record.deferred(review_record.all_rows(ROOT, kind)) if g == "設計工程の出口"}
    return sorted(out)


def full_review_note():
    """設計工程の出口の前の、全体の点検（docs/review/全体/）の様子。整合と技術の、いちばん新しい記録が今の設計書に対するものか"""
    sys.path.insert(0, os.path.join(HERE, "..", "design"))
    import review_record  # noqa: E402
    if not catalog.design_files(DESIGN):
        return ""
    left = []
    for kind, k in review_record.KINDS.items():
        got = review_record.full_records(ROOT, kind)
        st = review_record.read_record(os.path.join(ROOT, got[-1]))[0] if got else None
        if not st or not review_record.fresh(ROOT, DESIGN, st):
            left.append(f"{k['name']}（{'記録なし' if not got else got[-1] + ' の後に設計書が変わった'}）")
    if not left:
        return ""
    return ("出口の前に、全体の点検を回す: " + "・".join(left) + "。PR ごとの差分の点検では、別々の PR の組み合わせの食い違いが漏れるため、"
            "点検役に `review_record.py begin --full`（技術は `--full --kind 技術`）で全体を点検させ、docs/review/全体/ の記録を PR で入れる。")


def gate_todos(gate, exit_, states, stale, deferred=(), loose=0):
    """一括のとき、設計工程の出口を通るまで実装を止める。(案内, 実装を止めるか)
    deferred: 点検で「後で決める」にした issue のうち、関門が設計工程の出口のもの
    loose: issue に結んでいない未決の行の数"""
    if gate != "一括" or exit_:
        return [], False
    later = ("点検で「後で決める（設計工程の出口）」にした issue（" + "・".join(f"#{n}" for n in deferred) + "）も閉じる。") if deferred else ""
    left = {}
    for _, s in states.values():
        if s not in ("完了", "書かない", "廃止"):
            left[s] = left.get(s, 0) + 1
    why = (f"関門の単位が「一括」なので、設計工程の出口を通るまで実装の issue を勧めません（{GATE_FILE}）。"
           "出口の条件は harness/quality.md の「設計工程の出口」")
    if not states or left or stale or loose:
        shown = "・".join([f"{s} {n} 件" for s, n in sorted(left.items())] + ([f"転記待ち {len(stale)} 件"] if stale else [])
                          + ([f"結んでいない未決の行 {loose} 行"] if loose else []))
        return [Todo(79, "社員", "設計工程の出口まで" + (f"：{shown}" if shown else "：設計書がまだありません"), why,
                     "上の案内（（案）を確かめる・必須の見出しを埋める・未決の行を片付ける・転記する）を進める。業務の決定の issue（【業務の決定】）も"
                     "すべて閉じる。" + later + "全部そろうと「設計工程の出口を判定して記録する」に変わる")], True
    return [Todo(79, "案件リーダー", "設計工程の出口を判定して記録する",
                 "書類はすべて完了し、転記も済んでいます。" + why,
                 full_review_note() + later + "harness/quality.md の「設計工程の出口」の条件（業務の決定の issue と、点検で「後で決める（設計工程の出口）」にした issue がすべて閉じている・止める種別の点検結果（整合・技術）がない・"
                 "転記の PR を確かめた・人のレビュー指摘密度・業務の担当者の承認）を確かめ、"
                 f"{GATE_FILE} の「出口:」に日付と承認した人を書いて PR を出す。マージすると実装の issue を案内する")], True



def hardcode_allow():
    """直書きの許可の一覧（harness/hardcode-allow.txt）。[(行番号, パス, 文字, issue, 受け入れた理由)]"""
    sys.path.insert(0, os.path.join(HERE, "..", "lint", "common"))
    try:
        import hardcode  # noqa: E402
    except ImportError:
        return []
    return hardcode.allow_entries(ROOT)


def hardcode_todos(entries, open_issues=None):
    """許可の一覧の案内。open_issues を渡すと、閉じた issue に残る行も出す"""
    todos = []
    left = [e for e in entries if not e[4]]
    if not left:
        return todos
    by = {}
    for _, _, _, n, _ in left:
        by[n] = by.get(n, 0) + 1
    shown = "・".join(f"#{n} {c} 件" if n else f"issue なし {c} 件" for n, c in sorted(by.items(), key=lambda x: (x[0] is None, x[0] or 0)))
    if open_issues is not None:
        closed = sorted(n for n in by if n and n not in open_issues)
        if closed:
            todos.append(Todo(24, "社員", "閉じた issue の直書きの許可が残っている：" + "・".join(f"#{n}（{by[n]} 件）" for n in closed),
                              "issue を閉じても harness/hardcode-allow.txt の行が残ると、その直書きは警告のまま残り続けます",
                              "直書きを直す issue を作り直すか、その場所を直して行を消す。残すなら行の4列目に「受け入れる: 理由（決めた人・日付）」を書く"))
    todos.append(Todo(60, "社員", f"直書きの許可を減らす：{shown}",
                      "harness/hardcode-allow.txt の行は、業務の値・状態の直書きを一時的に警告にとどめています。単体工程を終える前に空にします"
                      "（docs/conventions.md の「値の持ち方」）",
                      "書いてある issue で直す。直すと Lint が「この行を消す」と出すので、同じ PR で消す。"
                      "残すなら行の4列目に「受け入れる: 理由（決めた人・日付）」を書く"))
    return todos

def ui_todos(root):
    """画面の見た目の案内（UI の4つの層。.github/skills/base-screen-mock/SKILL.md）"""
    todos = []
    tdir = os.path.join(root, "src", "main", "resources", "templates")
    pages = []
    for dp, _, files in os.walk(tdir):
        if "fragments" in dp.split(os.sep):
            continue
        pages += [os.path.join(dp, f) for f in files if f.endswith(".html")]
    ds = os.path.join(root, "docs", "design-system")
    skill = ".github/skills/base-screen-mock/SKILL.md"
    if not pages:
        return todos
    if not os.path.isdir(ds):
        todos.append(Todo(57, "社員", "デザインシステムを入れる",
                          f"画面の雛形が {len(pages)} 画面あるが、docs/design-system/ がない。色・文字・余白・部品が決まらないまま画面が増える",
                          f"tazuna-design の tools/install.py を、リポジトリの直下で人が流す（{skill} の「デザインシステムを入れる」）。"
                          "写したら S-12/D-02017 に版を書く"))
        return todos
    if not os.path.exists(os.path.join(root, "docs", "design", "theme.json")):
        todos.append(Todo(58, "社員", "色合い・雰囲気を決める（今は標準の藍）",
                          "雰囲気は案件で会話して決め、docs/design/theme.json に持つ。決めなければ標準のまま",
                          "設計の相棒（Copilot・Claude）に言葉で頼むと候補を3つ作るので、見比べて選ぶ（docs/design-system/theme.md）"))
    pending = []
    for p in sorted(glob.glob(os.path.join(root, "docs", "design", "S-21-*.md"))):
        inst = os.path.basename(p).split("_")[0]
        sec, lines = None, []
        for line in open(p, encoding="utf-8"):
            m = re.match(r"^##\s+(D-\d{5})", line)
            if m:
                sec = m.group(1)
                continue
            if sec == "D-02018" and re.match(r"^-\s*\[\d+\]", line) and "（廃止" not in line:
                lines.append(line)
        approved = any(re.search(r"\d{4}-\d{2}-\d{2}[^）]*業務承認", l) for l in lines)
        mocks = [m for l in lines for m in re.findall(r"docs/design/mock/[\w./-]+\.html", l)]
        if not approved or not mocks or not all(os.path.exists(os.path.join(root, m)) for m in mocks):
            pending.append(inst)
    if pending:
        shown = "・".join(pending[:6]) + (f" ほか {len(pending) - 6} 件" if len(pending) > 6 else "")
        todos.append(Todo(58, "社員", f"画面モックを作る・承認する：{len(pending)} 画面（{shown}）",
                          "画面の構成（S-21/D-02018）とモックが業務承認されていない画面は、並び・重みが決まらない。実装の後に直すと変更の依頼になる",
                          f"設計の相棒に、画面のまとまりごとに D-02018 とモックを頼む（{skill}）。レビューは1往復。承認したら案内役が決定の記録に番号で書き、D-02018 に「（名前 日付 業務承認 DR-0001）」を書く"))
    css = os.path.join(ds, "components.css")
    classes = set(re.findall(r"\.(ds-[\w-]+)", open(css, encoding="utf-8").read())) if os.path.exists(css) else set()
    if classes:
        bare = [p for p in pages if not (set(re.findall(r"ds-[\w-]+", open(p, encoding="utf-8").read())) & classes)]
        if bare:
            todos.append(Todo(61, "社員", f"見た目を反映する：{len(bare)} 画面（部品を使っていない画面の雛形）",
                              "デザインシステムの部品を使っていない画面は、ブラウザの素の表示のまま",
                              "モックが承認された画面から、実装の issue にする（雛形をモックと同じ部品で組み直す）。承認の前に反映しない"))
    return todos


def local_state(busy=None, busy_prs=None):
    """busy: 開いている PR で書いている最中の書類 {書類実体ID: 表示}（--local では空）"""
    busy = busy or {}
    todos, facts = [], {}
    cat = catalog.load(DESIGN) if os.path.isfile(os.path.join(DESIGN, "ID設計.md")) else None
    if cat is None:
        todos.append(Todo(90, "案件リーダー", "ID 設計の書き出し（docs/design/ID設計.md）を作る",
                          "書類一覧と設計書のツールが読む書き出しがありません",
                          "python3 scripts/design/id_design.py export"))
        return todos, facts, None
    if not cat.data.get("機能一覧"):
        # 機能一覧が空でも、システムに1つの書類（方式設計書など）は書類一覧に並ぶので、そちらは先に進められる
        todos.append(Todo(51, "社員", "機能一覧を、分かっている範囲で書く",
                          "機能ごとの書類（処理・画面・ジョブ・IF・帳票）は機能一覧から作ります。まだ1行もありません",
                          "docs/design/ID設計.xlsx の「機能一覧」シートに、外部設計で決まっている機能と画面・ジョブ・IF・帳票を書き、"
                          "python3 scripts/design/id_design.py list で書類一覧を作り直す。設計が進んで画面などが増えたら、足して list をやり直す"
                          "（番号は変わらず、新しい書類が末尾に増える）"))

    # 機能一覧と書類一覧のずれ
    sys.path.insert(0, os.path.join(HERE, "..", "design"))
    import id_design  # noqa: E402
    want = {(doc, name) for doc, name, _ in id_design.derive(cat.data, DESIGN)}
    have = {(r["書類ID"], r["名前"]) for r in cat.instances.values() if r["作成"] != "廃止"}
    if want - have or have - want:
        todos.append(Todo(52, "社員", "書類一覧を作り直す",
                          f"機能一覧・もとになる設計書と書類一覧が合っていません（足りない {len(want - have)}・余分 {len(have - want)}）",
                          "python3 scripts/design/id_design.py list を実行し、増えた書類の「作成」（書く・書かない）を決める"))

    files = catalog.design_files(DESIGN)
    states = report.doc_states(ROOT)
    nofile = [i for i, r in cat.instances.items() if r["作成"] == "書く" and i not in files]
    if nofile:
        first = not any(i in files for i in cat.instances)
        todos.append(Todo(53, "社員", f"設計の相棒に、設計書のドラフトを頼む（ファイルのない書類 {len(nofile)} 件）",
                          "書くと決めた書類のファイルがまだありません: " + "、".join(nofile[:6]) + ("…" if len(nofile) > 6 else "")
                          + "。ひな形（scaffold）は相棒がドラフトの PR の中で作ります。ひな形だけの PR はマージしない",
                          ("設計の相棒（design-partner）に、対象と上流（docs/upstream/）を伝えて頼む。"
                           + ("初めてなら、全体を「土台」として1本の PR で頼む（harness/how-to-develop.md の「土台 → 不足を足す → 仕上げる」）"
                              if first else "相棒が scaffold でひな形を作り、中身を書いてドラフトの PR を出す"))))
    lack = sorted(i for i, (_, st) in states.items() if st in ("未着手", "必須不足") and i in files and i not in busy)
    if busy:
        facts["busy"] = busy
    if lack:
        # ★ 共通の必須の見出しが空なのに、機能の書類が同じ設計項目を決めている（gaps.py。Lint も警告する）
        import gaps  # noqa: E402
        star = {(i, item): sorted({u for u, _ in users}) for i, item, _, users in gaps.stars(DESIGN, cat)}
        rows = []
        for i in lack:
            _, lines, na = catalog.parse_design(report.read(os.path.join(DESIGN, files[i])))
            written = {u for _, n, t, u in lines if n and not t.startswith("（廃止）")}
            need = [x for x, rec in cat.records.get(cat.instances[i]["書類ID"], {}).items()
                    if rec["記載"] == "必須" and x not in written | na]
            early = [x for x in need if (i, x) in star]
            names = [f"{x} {cat.items[x]['設計項目']}" + (f"（★ {'・'.join(star[(i, x)])} が先に決めている）" if x in early else "")
                     for x in need]
            rows.append((0 if early else 1, i, f"{i} {cat.instances[i]['名前']}: " + "、".join(names)))
        rows.sort()
        first = [r for r in rows if r[0] == 0]
        todos.append(Todo(55, "社員", f"必須の見出しが空の設計書を書く（{len(lack)} 件）",
                          "必須の見出しが埋まるまで、その書類は「完了」になりません。書かないと決めた見出しは「該当なし（理由）」と書く。"
                          "書き始めたら、まずドラフトの PR を出す（誰が書いているかが全員に見え、二重に書かずに済む）。"
                          + (f"★ の見出しは、機能の書類が先に決めているので、共通の方針・機能に任せる旨・該当なし（理由）のどれかを書く（{len(first)} 件の書類）"
                             if first else ""),
                          "\n".join(r[2] for r in rows)))

    # もとになる設計書の行がまだない書類の種類（例: S-20 のテーブル一覧が空なら、テーブル設計書が1枚もできない）
    import gaps  # noqa: E402
    for t in cat.data.get("書類の種類", []):
        m = id_design.SOURCE_RE.match(id_design.source_of(t))
        # もとになる書類のファイルがまだなければ案内しない（先に「設計の相棒にドラフトを頼む」が出る。ないファイルに書けとは言わない）
        src_files = [i for i, r in cat.instances.items() if r["書類ID"] == (m.group(1) if m else None) and i in files]
        if m and src_files and (t.get("状態") or "").strip() not in ("廃止", "使わない") \
                and not id_design.source_names(DESIGN, m.group(1), m.group(2)):
            src_doc = cat.docs.get(m.group(1), {}).get("書類名", m.group(1))
            src_item = cat.items.get(m.group(2), {}).get("設計項目", m.group(2))
            todos.append(Todo(54, "社員", f"{src_doc}の「{src_item}」を書く（{t['書類名']}はここから作る）",
                              f"{t['書類名']}は、{m.group(1)} の {m.group(2)} {src_item} の行ごとに1枚できます。まだ1行もありません",
                              f"{src_files[0]} {files[src_files[0]]} の「## {m.group(2)} {src_item}」に、1行1つ、行の先頭に名前を書く。"
                              "設計の PR をマージしたら python3 scripts/design/id_design.py list で書類一覧を作り直す"))
    nodll, unlisted = gaps.table_vs_ddl(ROOT, DESIGN)
    unknown = gaps.crud(ROOT, DESIGN, cat)[1]
    if nodll or unlisted or unknown:
        what = ([f"DDL がない {n}（{lid}）" for lid, n in nodll] + [f"テーブル一覧にない DDL {n}" for n in unlisted]
                + [f"CRUD の {n}（{lid}）がテーブル一覧にも DDL の列にもない" for lid, n in unknown])
        todos.append(Todo(56, "社員", f"テーブル一覧・DDL・CRUD をそろえる（{len(what)} 件）",
                          "、".join(what[:6]) + ("…" if len(what) > 6 else ""),
                          "テーブル一覧（S-20 の D-05020）が正。一覧にあるテーブルは db/schema/<テーブル名>.sql を書く（列の説明も）。"
                          "一覧にない DDL は一覧に足すか消す。CRUD の名前がテーブルなら一覧に足し、列なら DDL に足す"))

    # 転記
    sys.path.insert(0, os.path.join(HERE, "..", "design"))
    import transcribe  # noqa: E402
    st = transcribe.status(DESIGN, ROOT)
    stale = sorted(i for i, s in st.items() if s in ("要転記", "未転記"))
    transcribing = [p["ref"] for p in (busy_prs or []) if p.get("ref") and str(p.get("branch", "")).startswith("tazuna/transcribe")]
    designing = [p["ref"] for p in (busy_prs or []) if p.get("ref") and not str(p.get("branch", "")).startswith("tazuna/transcribe")
                 and any(INST_RE_FILE.match(f or "") for f in p.get("files") or [])]
    if stale and transcribing and designing:
        todos.append(Todo(60, "社員", f"転記の {'、'.join(transcribing)} は、設計の {'、'.join(designing)} が固まってからマージする",
                          "設計の PR が、まだ設計書を書き換えています。転記を先にマージしても、設計の PR をマージするとまた転記し直しになり、"
                          "確かめた分がむだになります",
                          "設計の PR をマージすると、CI が転記の PR を更新する。そのあとで、機能の横断面として要件・テスト仕様に過不足がないかを見てマージする"))
    elif stale and transcribing:
        todos.append(Todo(40, "社員", f"転記の {'、'.join(transcribing)} を確かめてマージする",
                          "設計書の変更を CI が自動で転記しました: " + "、".join(stale[:8]),
                          "機能の横断面として、要件・テスト仕様に過不足がないかを見てマージする。設計の誤りは設計書を直す（転記の PR は自動で更新される）"))
    elif stale:
        todos.append(Todo(40, "社員", f"設計書を転記する（{len(stale)} 件）",
                          "設計書が変わったのに、要件・テスト仕様・作業一覧に反映されていません: " + "、".join(stale[:8]),
                          "設計書の PR がマージされると CI が転記の PR を自動で出す（転記のワークフロー）。出ていなければ、"
                          "手元で python3 scripts/design/transcribe.py を実行し、転記の PR を出す"))
    bad = transcribe.hand_edits(DESIGN, ROOT)
    if bad:
        todos.append(Todo(5, "社員", "転記先が手で直されている",
                          "転記先は設計書から作り直すので、手で直した分は消えます",
                          "設計書の方を直して転記し直す（Lint の COMMON-008 にも出ます）"))

    reqs, _ = report.requirements(ROOT)
    refs = report.test_refs(ROOT)
    _, specs = report.requirements(ROOT)
    facts["handoff"] = [(f, lid, text) for f, rows in specs.items() for lid, text in rows if lid not in refs]
    facts["specs"] = sum(len(rows) for rows in specs.values())
    # 完了条件・テスト仕様がまだ1行もない要件（未決だけ）は、実装の issue を勧めない
    # （案）の未決が残る機能（土台のあと）は、仕上げるまで実装の issue を勧めない（決まるたびに作り直しになる）
    waiting = report.undecided_reqs(ROOT) | report.proposal_reqs(ROOT)
    # 関門の単位が一括なら、設計工程の出口を通るまで実装の issue を勧めない
    gate, exit_ = design_gate(ROOT)
    loose = [r for r in catalog.undecided_lines(DESIGN) if not r[3]] if cat and catalog.design_files(DESIGN) else []
    more, hold = gate_todos(gate, exit_, states, stale, deferred_to_exit(), len(loose))
    todos += more
    if hold:
        waiting = set(reqs)
    facts["design_hold"] = hold
    allow = hardcode_allow()
    facts["hardcode_allow"] = allow
    facts["hardcode_open"] = sum(1 for e in allow if not e[4])
    todos += hardcode_todos(allow)
    todos += ui_todos(ROOT)
    tagless, _ = report.untested_split(ROOT, reqs, refs)
    facts.update(reqs=reqs, untested=sorted(r for r in reqs if r not in refs and r not in waiting),
                 tagless=sorted(r for r in tagless if r not in waiting),
                 docs=states, done=sum(1 for _, s in states.values() if s == "完了"),
                 proposed=sum(1 for _, s in states.values() if s == "（案）あり"))
    return todos, facts, cat


# ---- GitHub ----

TRANSCRIBE_FAILED = "設計書の変更は統合先に入ったのに、転記の{pr}が出ていません。転記しないと、要件（docs/requirements/）が設計書より古いままになります"


def transcribe_failures_github(prs):
    """統合先のブランチごとに、最後の「転記」のワークフローが失敗していれば案内する（PR を作る権限の設定漏れが多い）"""
    since = (datetime.date.today() - datetime.timedelta(days=14)).isoformat()
    got = gh(f"repos/{{owner}}/{{repo}}/actions/workflows/tazuna-transcribe.yml/runs?status=completed&created=%3E%3D{since}&per_page=100")
    last = {}
    for r in (got or {}).get("workflow_runs", []) if isinstance(got, dict) else []:
        last.setdefault(r.get("head_branch"), r)  # 新しい順
    opened = {(p.get("head") or {}).get("ref") for p in prs}
    out = []
    for br, r in sorted(last.items()):
        if r.get("conclusion") != "failure" or f"tazuna/transcribe-{br.replace('/', '-')}" in opened:
            continue
        out.append(Todo(35, "案件リーダー", f"転記のワークフローが失敗している（{br}）", TRANSCRIBE_FAILED.format(pr=" PR "),
                        f"ログ（{r.get('html_url', '')}）に「not permitted to create or approve pull requests」があれば、"
                        "Settings → Actions → General の「Allow GitHub Actions to create and approve pull requests」をオンにして、"
                        "失敗した「転記」を Re-run する（転記の結果はブランチ tazuna/transcribe-… に push 済みのことがある）。"
                        "ほかの原因ならログを読む。急ぐなら手元で python3 scripts/design/transcribe.py を実行して PR を出す"))
    return out


def github_state(facts):
    todos, gfacts = [], {}
    default = (gh("repos/{owner}/{repo}") or {}).get("default_branch") or "main"
    run = (gh(f"repos/{{owner}}/{{repo}}/actions/runs?event=push&branch={default}&per_page=1") or {}).get("workflow_runs") or []
    if run and run[0].get("conclusion") == "failure":
        todos.append(main_failed_todo(run[0].get("head_sha", "")[:7], run[0].get("html_url", "")))
    prs = gh("repos/{owner}/{repo}/pulls?state=open&per_page=100")
    if prs is None:
        gfacts["github"] = "見られません（gh が使えない、またはログインしていない）"
        return todos, gfacts
    issues = [i for i in (gh("repos/{owner}/{repo}/issues?state=open&per_page=100") or []) if "pull_request" not in i]
    allow = [e for e in facts.get("hardcode_allow", []) if not e[4]]
    if allow:
        todos += [t for t in hardcode_todos(allow, {i["number"] for i in issues}) if t.rank < 60]
    base = [i for i in (gh("repos/{owner}/{repo}/issues?state=all&per_page=100") or [])
            if "pull_request" not in i and (i.get("title") or "").startswith(FOUNDATION_TITLE)]
    gfacts["merged"] = [(p["number"], p.get("body") or "") for p in (gh("repos/{owner}/{repo}/pulls?state=closed&per_page=100") or [])
                        if p.get("merged_at")]
    gfacts["foundation"] = "none" if not base else ("open" if any(i.get("state") == "open" for i in base) else "closed")
    for pr in prs:
        n, title = pr["number"], pr["title"]
        copilot = any(a["login"] == "Copilot" for a in pr.get("assignees") or [])
        runs = (gh(f"repos/{{owner}}/{{repo}}/actions/runs?head_sha={pr['head']['sha']}&per_page=50") or {}) \
            if pr.get("head") else {}
        runs = runs.get("workflow_runs", []) if isinstance(runs, dict) else []
        agent = [r for r in runs if re.match(r"(Running Copilot|Addressing comment)", r["name"])]
        working = [r for r in (gh(f"repos/{{owner}}/{{repo}}/actions/runs?branch={pr['head']['ref']}&status=in_progress&per_page=20") or {}).get("workflow_runs", [])
                   if re.match(r"(Running Copilot|Addressing comment)", r["name"])]
        ci = [r for r in runs if r["name"] == "verify"]
        if working:
            todos.append(Todo(30, "—", f"PR #{n} は Copilot が作業中", title, "終わるのを待つ（終わると CI が動き、承認待ちになることがあります）"))
            continue
        if any(r.get("conclusion") == "action_required" for r in ci):
            todos.append(Todo(1, "社員", f"PR #{n} の CI を承認する",
                              "Copilot の PR は、push のたびに人が承認するまで CI が動きません",
                              f"PR #{n} の画面で「Approve and run workflows」を押す"))
            continue
        if any(r.get("conclusion") == "failure" for r in ci):
            todos.append(Todo(2, "社員", f"PR #{n} の CI が失敗している",
                              "Lint かテストが落ちています",
                              f"PR #{n} の「Checks」で失敗したジョブを開く。直すのが PR の作者なら、@copilot で直し方をコメントする。"
                              "ハーネス（Lint・hooks）の誤りに見えるなら標準化チームに伝える"))
            continue
        body = pr.get("body") or ""
        comments = [c.get("body") or "" for c in (gh(f"repos/{{owner}}/{{repo}}/issues/{n}/comments?per_page=100") or [])
                    if (c.get("user") or {}).get("type") != "Bot" and (c.get("user") or {}).get("login") != "Copilot"]
        open_q = open_questions(body, comments)
        if open_q:
            todos.append(question_todo(f"PR #{n}", n, open_q,
                                       "設計書の穴なら設計書を直して転記し、PR に「@copilot main を取り込んで…」とコメントする。"
                                       "業務で決めることなら決めて設計書に書く"))
        elif ci and all(r.get("conclusion") == "success" for r in ci[:1]) and f"#{n}" not in facts.get("review_blocked", ()) \
                and not str((pr.get("head") or {}).get("ref", "")).startswith("tazuna/transcribe"):  # 転記の PR は転記の案内で出す
            todos.append(Todo(20, "社員", f"PR #{n} をレビューしてマージする",
                              "CI が通っています" + ("（Copilot の PR）" if copilot else ""),
                              f"PR #{n} の「tazuna の PR レポート」のコメントで、テスト仕様の行と未対応の作業を確かめる。"
                              "問題なければ「Ready for review」→ 承認 → Squash and merge"))
    # 要件と issue
    linked = set(report.issues_for(facts.get("untested", []), report.req_labels(ROOT),
                                   [(i["number"], i.get("title") or "", i.get("body") or "") for i in issues]))
    for i in issues:
        if is_bug(i):
            ref = re.compile(rf"#{i['number']}\b")
            fixing = "、".join(f"PR #{p['number']}" for p in prs
                              if ref.search((p.get("title") or "") + (p.get("body") or "")))
            todos += bug_todos(i, i["number"], i.get("body"), bool(i.get("assignees")),
                               f"issue #{i['number']} の Assignees で Copilot を選ぶ", fixing)
            continue
        found = REQ_RE.findall((i.get("title") or "") + (i.get("body") or ""))
        if found and not any(a["login"] == "Copilot" for a in i.get("assignees") or []) \
                and not any(str(i["number"]) in (p.get("body") or "") for p in prs):
            todos.append(Todo(25, "社員", f"issue #{i['number']} を Copilot に割り当てる",
                              f"要件 {', '.join(sorted(set(found)))} の issue が、まだ誰にも渡っていません",
                              f"issue #{i['number']} の Assignees で Copilot を選ぶ"))
    todos += transcribe_failures_github(prs)
    gfacts["prs"], gfacts["issues"] = len(prs), len(issues)
    gfacts["unlinked"] = [r for r in facts.get("untested", []) if r not in linked]
    return todos, gfacts


# ---- GitLab ----
# GitLab では、エージェントは手元（VS Code の Copilot）で動く。MR は作業する人が作り、CI の承認待ちはない。

def transcribe_failures_gitlab(mrs):
    """統合先のブランチごとに、最後の transcribe ジョブが失敗していれば案内する（トークンの設定漏れが多い）"""
    jobs = gitlab.api("projects/:id/jobs?per_page=100", root=ROOT, first_page=True) or []
    last = {}
    for j in jobs:  # 新しい順
        if j.get("name") == "transcribe" and j.get("status") in ("success", "failed"):
            last.setdefault(j.get("ref"), j)
    opened = {m.get("source_branch") for m in mrs}
    out = []
    for br, j in sorted(last.items()):
        if j.get("status") != "failed" or f"tazuna/transcribe-{br.replace('/', '-')}" in opened:
            continue
        out.append(Todo(35, "案件リーダー", f"転記のジョブが失敗している（{br}）", TRANSCRIBE_FAILED.format(pr=" MR "),
                        f"ログ（{j.get('web_url', '')}）に「コミットできませんでした」「MR を出せませんでした」があれば、"
                        "Settings → CI/CD → Variables の TAZUNA_GITLAB_TOKEN（プロジェクトのアクセストークン。ロール Developer 以上・スコープ api・"
                        "マスクする）を確かめて、ジョブを Retry する。ほかの原因ならログを読む。"
                        "急ぐなら手元で python3 scripts/design/transcribe.py を実行して MR を出す"))
    return out


def gitlab_state(facts):
    todos, gfacts = [], {}
    pipes = gitlab.api("projects/:id/pipelines?source=push&ref=" + urllib.parse.quote(os.environ.get("CI_DEFAULT_BRANCH", "main"))
                       + "&per_page=1", root=ROOT) or []
    if pipes and isinstance(pipes, list) and pipes[0].get("status") == "failed":
        todos.append(main_failed_todo((pipes[0].get("sha") or "")[:7], pipes[0].get("web_url", "")))
    mrs = gitlab.api("projects/:id/merge_requests?state=opened&per_page=100", root=ROOT)
    if mrs is None:
        gfacts["gitlab"] = "見られません（TAZUNA_GITLAB_TOKEN か GITLAB_TOKEN に、read_api のトークンを入れてください）"
        return todos, gfacts
    issues = gitlab.api("projects/:id/issues?state=opened&per_page=100", root=ROOT) or []
    allow = [e for e in facts.get("hardcode_allow", []) if not e[4]]
    if allow:
        todos += [t for t in hardcode_todos(allow, {i.get("iid") for i in issues}) if t.rank < 60]
    base = [i for i in (gitlab.api("projects/:id/issues?state=all&per_page=100&search=" + urllib.parse.quote(FOUNDATION), root=ROOT) or [])
            if (i.get("title") or "").startswith(FOUNDATION_TITLE)]
    gfacts["merged"] = [(m["iid"], m.get("description") or "")
                        for m in (gitlab.api("projects/:id/merge_requests?state=merged&per_page=100", root=ROOT) or [])]
    gfacts["foundation"] = "none" if not base else ("open" if any(i.get("state") == "opened" for i in base) else "closed")
    for mr in mrs:
        n, title = mr["iid"], mr["title"]
        one = gitlab.api(f"projects/:id/merge_requests/{n}", root=ROOT) or mr
        pipe = (one.get("head_pipeline") or {}).get("status")
        if one.get("draft") or one.get("work_in_progress"):
            todos.append(Todo(30, "—", f"MR !{n} は作業中（下書き）", title,
                              "作業する人が終えて「Mark as ready」にするのを待つ"))
            continue
        if pipe in ("running", "pending", "created", "waiting_for_resource", "preparing"):
            todos.append(Todo(30, "—", f"MR !{n} の CI が動いている", title, "終わるのを待つ"))
            continue
        hp = (one.get("head_pipeline") or {}).get("id")
        jobs = gitlab.api(f"projects/:id/pipelines/{hp}/jobs?per_page=100", root=ROOT) if hp else None
        if any(j.get("name") == "draft-mr" for j in jobs or []):
            todos.append(Todo(3, "社員", f"MR !{n} は、ドラフトのときの CI のまま",
                              "GitLab はドラフトを外してもパイプラインを動かし直しません。ドラフトの間は、設計書の点検と（案）の確認が警告だけなので、"
                              "このままだと確かめないままマージできてしまいます",
                              f"MR !{n} の「Pipelines」で「Run pipeline」を押し、通ってからレビューする"))
            continue
        if pipe == "manual":
            todos.append(Todo(1, "社員", f"MR !{n} の CI に、手で動かすジョブがある",
                              "手で動かすジョブが終わるまで、パイプラインが完了しません",
                              f"MR !{n} の「Pipelines」で、止まっているジョブの再生ボタンを押す"))
            continue
        if pipe in ("failed", "canceled"):
            todos.append(Todo(2, "社員", f"MR !{n} の CI が失敗している",
                              "Lint かテストが落ちています",
                              f"MR !{n} の「Pipelines」で失敗したジョブを開き、MR の作者が手元の Copilot で直す。"
                              "ハーネス（Lint・hooks）の誤りに見えるなら標準化チームに伝える"))
            continue
        body = one.get("description") or ""
        notes = [x.get("body") or "" for x in (gitlab.api(f"projects/:id/merge_requests/{n}/notes?per_page=100", root=ROOT) or [])
                 if not x.get("system")]
        open_q = open_questions(body, notes)
        if open_q:
            todos.append(question_todo(f"MR !{n}", n, open_q,
                                       "設計書の穴なら設計書を直して転記し、MR の作者に取り込んでもらう。"
                                       "業務で決めることなら決めて設計書に書く"))
        elif pipe == "success" and f"!{n}" not in facts.get("review_blocked", ()) \
                and not str(one.get("source_branch", "")).startswith("tazuna/transcribe"):  # 転記の MR は転記の案内で出す
            todos.append(Todo(20, "社員", f"MR !{n} をレビューしてマージする",
                              "CI が通っています",
                              f"MR !{n} の「tazuna の PR レポート」のメモで、テスト仕様の行と未対応の作業を確かめる。"
                              "問題なければ承認（Approve）→「Squash commits」を付けてマージ"))
        elif pipe is None:
            todos.append(Todo(15, "社員", f"MR !{n} の CI が動いていない",
                              "MR のパイプラインがありません（.gitlab-ci.yml の取り込み漏れ、または Runner がない）",
                              f"MR !{n} の「Pipelines」で「Run pipeline」を押す。動かなければ案件リーダーに伝える"))
    linked = set(report.issues_for(facts.get("untested", []), report.req_labels(ROOT),
                                   [(i["iid"], i.get("title") or "", i.get("description") or "") for i in issues]))
    for i in issues:
        if is_bug(i):
            ref = re.compile(rf"#{i['iid']}\b")
            fixing = "、".join(f"MR !{m['iid']}" for m in mrs
                              if ref.search((m.get("title") or "") + (m.get("description") or "")))
            todos += bug_todos(i, i["iid"], i.get("description"), bool(i.get("assignees")),
                               f"issue #{i['iid']} の Assignee に作業する人を入れる", fixing)
            continue
        found = REQ_RE.findall((i.get("title") or "") + (i.get("description") or ""))
        ref = re.compile(rf"#{i['iid']}\b")
        if found and not i.get("assignees") and not any(ref.search(m.get("description") or "") for m in mrs):
            todos.append(Todo(25, "案件リーダー", f"issue #{i['iid']} の担当者を決める",
                              f"要件 {', '.join(sorted(set(found)))} の issue が、まだ誰にも渡っていません",
                              f"issue #{i['iid']} の Assignee に作業する人を入れる。その人が手元の Copilot に issue の本文を渡して作業し、MR を出す"))
    todos += transcribe_failures_gitlab(mrs)
    gfacts["prs"], gfacts["issues"] = len(mrs), len(issues)
    gfacts["unlinked"] = [r for r in facts.get("untested", []) if r not in linked]
    return todos, gfacts


def owner_todos(gfacts):
    """【業務の確認】の issue（owners.py proposals --apply が作る）の、担当ごとの残りと期限切れ"""
    have = owners.Hub(ROOT).issues()
    rows = owners.status(have or [])
    gfacts["owners"] = [r for r in rows if r[1]]
    out = []
    for who, left, due, late, num, assigned in rows:
        if not assigned and left:
            out.append(Todo(13, "案件リーダー", f"#{num}（{who} の業務の確認）に担当者を手で割り当てる",
                            "担当欄の名前にアカウントがないので、issue に担当者を付けられませんでした。このままだと誰にも通知が届きません",
                            f"#{num} の Assignees でその人を選ぶ。次から自動にするなら、ID設計.xlsx の担当者シートに名前とアカウント"
                            "（グループなら代表も）を書く"))
        if late:
            out.append(Todo(15, "社員", f"{who} の業務の確認が期限（{due}）を過ぎている（残り {left} 行・#{num}）",
                            "（案）の答えが来ないと、その書類は転記もレビューも進みません",
                            f"{who} さんに #{num} で答えてもらう。難しければ期限を延ばすか、ID設計.xlsx の書類一覧で確認する人を替えて "
                            "owners.py proposals --apply をやり直す"))
        elif not left:
            out.append(Todo(25, "設計の相棒", f"#{num}（{who}）の答えを設計書に入れる",
                            "答えがそろっています（全部の行にチェックが付いた）",
                            f"設計の相棒に「#{num} の答えのとおり設計書を直して」と頼む。入れ終わったら owners.py proposals --apply で issue を閉じる"))
    return out


FOUNDATION = "土台"
FOUNDATION_TITLE = "【土台】"


def foundation_tasks(cat=None):
    """土台の作業一覧（共通の書類＝機能に属さない書類から転記した作業一覧のファイル）"""
    cat = cat or (catalog.load(DESIGN) if os.path.isfile(os.path.join(DESIGN, catalog.SNAPSHOT)) else None)
    files = sorted({t for _, _, t in report.tasks(ROOT)})
    if not cat:
        return []
    return [t for t in files if os.path.basename(t)[:8] in cat.instances and cat.function_of(os.path.basename(t)[:8]) is None]


JOB_RE = re.compile(r"\bJ\d{3}\b")
JOB_ORDER_ITEM = "D-08003"  # バッチ設計書の「先行・後続関係」


def _job_deps(cat):
    """{機能: {先行ジョブの機能}}。バッチ設計書の先行・後続関係（D-08003）の「先行は J110」と「J110→J120→J130」から"""
    job_func = {}
    for inst, name in catalog.design_files(DESIGN).items():
        m = re.match(r"S-\d{2}-\d{3}_(J\d{3})", name)
        if m and cat.function_of(inst):
            job_func[m.group(1)] = cat.function_of(inst)
    deps = {}
    for inst, name in catalog.design_files(DESIGN).items():
        f = cat.function_of(inst)
        text = open(os.path.join(DESIGN, name), encoding="utf-8").read()
        sec = re.search(r"^## " + JOB_ORDER_ITEM + r"[^\n]*\n(.*?)(?=^## |\Z)", text, re.M | re.S)
        if not sec:
            continue
        body = sec.group(1)
        for chain in re.findall(r"J\d{3}(?:\s*→\s*J\d{3})+", body):
            jobs = JOB_RE.findall(chain)
            for a, b in zip(jobs, jobs[1:]):
                if a in job_func and b in job_func and job_func[a] != job_func[b]:
                    deps.setdefault(job_func[b], set()).add(job_func[a])
        if f:
            for part in re.findall(r"先行は([^、。後]*)", body):
                for a in JOB_RE.findall(part):
                    if a in job_func and job_func[a] != f:
                        deps.setdefault(f, set()).add(job_func[a])
    return deps


def req_order(reqs, cat=None):
    """要件を実装の順に並べる。(並べた要件, {要件: [先に要る要件]})。順の決め方は req_order_full"""
    out, need, _ = req_order_full(reqs, cat)
    return out, need


def req_order_full(reqs, cat=None):
    """要件を実装の順に並べる。(並べた要件, {要件: [先に要る要件]}, [循環した機能の要件の組])。
    先に要る機能は、次の3つで決める（tazuna #75）。
    - データ: CRUD の行（D-05006）で「〜を作成する」テーブルを作る機能が、そのテーブルを使う機能より先（作る機能が1つに決まるテーブルだけ）
    - ジョブの先行: バッチ設計書の先行・後続関係（D-08003）で先行のジョブの機能が先
    - 参照: 機能の設計書の行が、ほかの機能の行IDを指していれば、指された機能が先。ただし片方向のときだけ（互いに指し合う機能は、
      行の参照が多いだけで、どちらが先とは言えない）
    循環が残ったら、ほかから使われる数が多い機能を仮に先にし、循環した組を返す"""
    cat = cat or (catalog.load(DESIGN) if os.path.isfile(os.path.join(DESIGN, catalog.SNAPSHOT)) else None)
    if not cat:
        return sorted(reqs), {}, []
    center = {}
    for r in reqs:
        m = re.match(r"REQ-(\d{2})(\d{3})$", r)
        center[r] = cat.function_of(f"S-{m.group(1)}-{m.group(2)}") if m else None
    refs = {}  # 機能 → 指している別の機能
    for inst, name in catalog.design_files(DESIGN).items():
        f = cat.function_of(inst)
        if not f:
            continue
        text = open(os.path.join(DESIGN, name), encoding="utf-8").read()
        for ref in set(re.findall(r"(S-\d{2}-\d{3})/D-\d{5}", text)):
            g = cat.function_of(ref) if ref in cat.instances else None
            if g and g != f:
                refs.setdefault(f, set()).add(g)
    deps = {f: {g for g in gs if f not in refs.get(g, set())} for f, gs in refs.items()}  # 片方向の参照だけ
    for f, gs in _job_deps(cat).items():
        deps.setdefault(f, set()).update(gs)
    # データの依存: CRUD の行（D-05006）で「〜を作成する」テーブルを作る機能は、そのテーブルを使う機能より先
    try:
        import gaps
        known = {t.lower() for t in list(gaps.ddl(ROOT)) + list(gaps.tables(DESIGN))}
        makers, users = {}, {}
        for inst, (_, _, live) in gaps.written(DESIGN, cat).items():
            f = cat.function_of(inst)
            if not f:
                continue
            for _, item, text in live:
                if item != gaps.CRUD_ITEM:
                    continue
                for part in re.split(r"[、。]", text):
                    names = [w.lower() for w in re.findall(r"[A-Za-z_][A-Za-z0-9_]*", part) if w.lower() in known]
                    users.setdefault(f, set()).update(names)
                    if "作成" in part or "登録" in part:
                        for t in names:
                            makers.setdefault(t, set()).add(f)
        for f, ts in users.items():
            for t in ts:
                ms = makers.get(t, set())
                if len(ms) == 1 and f not in ms:  # 作る機能が1つに決まるテーブルだけ（共通の記録は依存にしない）
                    deps.setdefault(f, set()).add(next(iter(ms)))
    except Exception:  # noqa: BLE001  CRUD が読めなくても、行の参照だけで並べる
        pass
    used = {}
    for f, gs in deps.items():
        for g in gs:
            used[g] = used.get(g, 0) + 1
    by_func = {}
    for r in sorted(reqs):
        by_func.setdefault(center[r], []).append(r)
    left, done, out, cycles = set(by_func), set(), [], []
    while left:  # 機能の単位で並べ、同じ機能の要件はまとめて出す
        # 先に要る機能のうち、まだ並べていないもの（並べる対象にない機能は、作ってあるか、別に進めるものとして待たない）
        ready = [g for g in left if not g or not ((deps.get(g, set()) & left) - {g})]
        if not ready:  # 循環: ほかから使われる数が多い機能を仮に先にする
            g = min(left, key=lambda g: (-used.get(g, 0), by_func[g][0]))
            blockers = sorted(x for b in (deps.get(g, set()) & left) - {g} for x in by_func.get(b, [])[:1])
            cycles.append([by_func[g][0]] + blockers)
            ready = [g]
        ready.sort(key=lambda g: (-used.get(g, 0), by_func[g][0]))
        g = ready[0]
        out += by_func[g]
        left.discard(g)
        done.add(g)
    need = {r: sorted({x for g in deps.get(center[r], ()) for x in by_func.get(g, []) if x != r}) for r in reqs}
    return out, need, cycles


def impl_todos(unlinked, hold, foundation, tagless=()):
    """設計の関門を通ったあとの実装の案内。土台（共通の作業一覧）を先に、機能は依存の順に。
    foundation: 【土台】の issue の状態（"none"・"open"・"closed"。手元では None ＝ 分からない）
    tagless: 付け忘れの見込みの要件（作ってあるが要件のタグがない）。issue を作る案内ではなく、タグを付ける案内にする"""
    tag = [r for r in unlinked if r in set(tagless)]
    unlinked = [r for r in unlinked if r not in set(tagless)]
    pre = [Todo(34, "社員", f"作ってある要件のテストに要件のタグを付ける（{len(tag)} 件）",
                "要件の設計書の行をテストかコードが指していますが、要件の @Tag(\"REQ-xxxxx\") がありません: " + "、".join(tag),
                "その要件の完了条件を確かめているテストに、要件の @Tag を足す issue を1本作る（本体は変えない）")] if tag else []
    if hold or not unlinked:
        return pre + [Todo(35, "社員", f"{r} を実装する issue を作る", "要件は決まっているのに、テストも開いている issue もありません",
                     f"python3 scripts/report/next.py --issue {r} で下書きを作り、範囲を書いて issue にする") for r in unlinked]
    out = list(pre)
    base = foundation_tasks()
    if base and foundation in (None, "none"):
        out.append(Todo(33, "社員", f"土台（共通の作業一覧 {len(base)} 件）を実装する issue を作る",
                        "方式・データ（DDL）・セキュリティ・共通部品などの共通の作業は、どの要件の issue にも属さず、"
                        "機能はみなこれに乗ります。先に作らないと、機能ごとにばらばらに作られます"
                        + ("（手元では issue を見ないので、作り済みなら飛ばす）" if foundation is None else ""),
                        "python3 scripts/report/next.py --issue 土台 で下書きを作り、タイトルの頭に【土台】を付けて issue にする。"
                        "閉じるまで、機能の issue は作らない"))
    if base and foundation == "open":
        out.append(Todo(36, "—", f"機能の実装 {len(unlinked)} 件は、【土台】の issue が閉じてから",
                        "土台ができる前に機能を作ると、共通の部品を機能ごとに作ってしまいます",
                        "【土台】の issue を先に進める"))
        return out
    order, need, cycles = req_order_full(unlinked)
    if cycles:
        out.append(Todo(35, "社員", "実装の順が決まらない機能がある（互いに先に要る）",
                        "依存が循環しているので、下の順は仮です: " + "、".join(" ⇄ ".join(c) for c in cycles),
                        "どちらの機能を先に作るかを決め、issue の「始める時期」に書く"))
    for k, r in enumerate(order):
        need_r = need.get(r, [])
        out.append(Todo(35, "社員", f"{r} を実装する issue を作る（{k + 1} 番目）",
                        "要件は決まっているのに、テストも開いている issue もありません"
                        + (f"。先に要る機能: {'・'.join(need_r)}" if need_r else "。ほかの機能に頼らない"),
                        f"python3 scripts/report/next.py --issue {r} で下書きを作り、範囲を書いて issue にする"
                        + ("（土台のあと）" if base else "")))
    return out


def open_unhandled(merged):
    """マージした PR の「未対応: 行ID（理由）」のうち、まだ残っているもの。{行ID: (理由, 行き先, PR 番号)}。
    残っていない: その行IDのテストがある（@Tag）・理由に issue 番号（#n）がある・あとの PR で「対応: 行ID」と書いた"""
    tested = set(report.test_refs(ROOT))
    done, out = set(), {}
    for num, body in sorted(merged):
        for line in report.body_lines(body, "対応"):
            done.update(re.findall(r"S-\d{2}-\d{3}/D-\d{5}(?:/\d+)?", line))
        for lid, reason in report.unhandled(body).items():
            out[lid] = (reason, report.unhandled_kind(reason), num)
    return {lid: v for lid, v in out.items()
            if lid not in tested and lid not in done and not re.search(r"#\d+", v[0])}


def unhandled_todos(left):
    """残っている未対応を、行き先ごとに案内する（未決は後で決める issue で追うので出さない）"""
    out = []
    ops = sorted(l for l, v in left.items() if v[1] == "運用")
    other = sorted(l for l, v in left.items() if v[1] == "その他")
    base = sorted(l for l, v in left.items() if v[1] == "土台")
    trial = sorted(l for l, v in left.items() if v[1] == "試験")
    if trial:
        out.append(Todo(42, "案件リーダー", f"結合試験に回した未対応 {len(trial)} 行を、試験への引き渡しの issue に結ぶ",
                        "単体では確かめられないとして残した行です。試験の担当に渡さないと、誰も確かめません（"
                        + "・".join(trial[:4]) + ("…" if len(trial) > 4 else "") + "）",
                        "試験への引き渡しの issue（なければ作る）に行を足す。足したら、以後の PR の未対応の理由に issue 番号（#n）を書く"))
    if base:
        out.append(Todo(39, "案件リーダー", f"土台に回した未対応 {len(base)} 行を【土台】の issue に結ぶ",
                        "機能の PR が「仕組みが土台にない」として残した行です。土台で作らないと、どの機能でも守れません（"
                        + "・".join(base[:4]) + ("…" if len(base) > 4 else "") + "）",
                        "開いている【土台】の issue に行を足す（閉じていれば --issue 土台 で下書きを作り直す）。作ったら、その PR の本文に「対応: 行ID」と書く"))
    if ops:
        out.append(Todo(40, "案件リーダー", f"基盤・運用に回した未対応 {len(ops)} 行を【運用】の issue に結ぶ",
                        "アプリの外（基盤・運用）でやることは、誰かに渡さないと誰もやりません（" + "・".join(ops[:4]) + ("…" if len(ops) > 4 else "") + "）",
                        "python3 scripts/report/next.py --issue 運用 で下書きを作り、基盤・運用の担当に渡す。"
                        "渡したら、以後の PR の未対応の理由に issue 番号（#n）を書く"))
    if other:
        out.append(Todo(41, "案件リーダー", f"行き先の分からない未対応 {len(other)} 行の行き先を決める",
                        "理由から、機能・基盤・未決のどれに回すかが読めません（" + "・".join(other[:4]) + ("…" if len(other) > 4 else "") + "）",
                        "機能でやるなら機能の issue に、基盤・運用なら【運用】の issue に結ぶ。直したら、あとの PR の本文に「対応: 行ID」と書く"))
    return out


def merged_bodies():
    """マージした PR の本文（--issue の下書き用。見られなければ空）"""
    try:
        import changes
        if changes.platform(ROOT) == "gitlab":
            return [(m["iid"], m.get("description") or "")
                    for m in (gitlab.api("projects/:id/merge_requests?state=merged&per_page=100", root=ROOT) or [])]
        out = []
        for p in gh("repos/{owner}/{repo}/pulls?state=closed&per_page=100") or []:
            if not p.get("merged_at"):
                continue
            body = p.get("body") or ""
            # エージェント（Copilot など）が作った PR は、本文を直せずにコメントへ対応・未対応を書くことがある
            user = p.get("user") or {}
            if user.get("type") == "Bot" or "copilot" in (user.get("login") or "").lower():
                body = report.with_comments(body, [c.get("body") or "" for c in
                                                   (gh(f"repos/{{owner}}/{{repo}}/issues/{p['number']}/comments") or [])])
            out.append((p["number"], body))
        return out
    except Exception:  # noqa: BLE001
        return []


def ops_draft():
    left = open_unhandled(merged_bodies())
    ops = sorted((l, v) for l, v in left.items() if v[1] == "運用")
    return "\n".join([
        "タイトル: 【運用】アプリの外（基盤・運用）でやること", "",
        "## やること", "", "実装の PR で「基盤・運用の範囲」として未対応にした行を、基盤・運用の担当が引き受ける。"
        "アプリの受け持ち分は各 PR で作ってある（なければその PR に戻す）。", "",
        "## 行", "", *([f"- [ ] `{l}` {v[0]}（PR #{v[2]}）" for l, v in ops] or ["- （今はなし）"]), "",
        "関門: 結合試験の前", ""])


ISSUE_SIZE = 40  # 1つの issue の行の目安（仮の値）。超えると1回の作業で終わらず、残りが名前だけの未対応になりやすい。harness/metrics.md の「issue の大きさと作業の往復」で見直す


def open_task_count(paths):
    """作業一覧のファイルの、まだ済んでいない行（- [ ]）の数"""
    n = 0
    for t in paths:
        try:
            n += sum(1 for l in open(os.path.join(ROOT, t), encoding="utf-8") if re.match(r"^\s*-\s*\[ \]", l))
        except OSError:
            pass
    return n


def size_note(n, what):
    """issue が大きいときの注意（下書きの先頭に置く）"""
    if n <= ISSUE_SIZE:
        return []
    return [f"> 注意（下書きを作った人へ）: {what}の行が {n} 行あります（目安 {ISSUE_SIZE} 行まで。仮の値で、harness/metrics.md で見直す）。1回の作業で終わらないと、"
            "残りが行き先のない未対応になりやすいので、作業一覧ごと・仕組みごとにいくつかの issue に分けてから割り当ててください。"
            "この注意は issue に貼る前に消す。", ""]


def foundation_draft():
    tasks = foundation_tasks()
    schema = sorted(os.path.relpath(p, ROOT) for p in __import__("glob").glob(os.path.join(ROOT, "db", "schema", "*.sql")))
    return "\n".join([
        "タイトル: 【土台】共通の作業一覧を実装する", "",
        *size_note(open_task_count(tasks), "作業一覧"),
        "## やること", "", "機能の実装が乗る土台（方式・データ・セキュリティ・共通部品）を作る。機能の画面や処理は作らない。", "",
        "## 完了条件", "",
        "下の作業一覧の行がすべて実装され（または PR の本文に「未対応: 行ID（理由）」）、DDL からデータベースを作れて、Lint とテストが通ること。", "",
        "## 読むもの", "",
        "1. `AGENTS.md`", *[f"{k}. `{t}`（作業一覧）" for k, t in enumerate(tasks, 2)],
        *([f"{2 + len(tasks)}. " + "・".join(f"`{s}`" for s in schema) + "（テーブル・列の意味と制約は DDL が正）"] if schema else []), "",
        "## 範囲", "", "- 範囲内: 作業一覧の行（全機能でそろえる方式・共通部品・データベース・セキュリティ・ログ・メッセージ）",
        "- 範囲外: 機能ごとの画面・処理（REQ の issue でやる）",
        "- 作業一覧の行のうち対応しないものは、PR の本文に「未対応: 行ID（理由）」で書く。大きければ、この issue をいくつかの PR に分けてよい。", "",
        "## 決まりごと", "",
        "- `docs/requirements/`・`docs/design/ID設計.*`・`docs/domain/invariants.md`・`base-*` スキル・共通 Lint・hooks は編集できない。",
        "- 設計書に書かれていないことは推測で埋めず、PR に質問として書く。",
        "- PR には実行したコマンドと結果を貼る。", ""])


# ---- 標準化チームへの引き渡し（rule-log の「直す場所」が「型」の行） ----

TO_STANDARD = "型へ"
HANDED_RE = re.compile(r"標準化チームへ[:：]|tazuna v\d")  # 渡した（issue の URL か番号）か、tazuna の版で直った


def rule_log_rows():
    """harness/rule-log.md の行。[{列名: 値, "_line": 行番号}]。見出しの行で列を読む（「直す場所」の列がない古い表も読む）"""
    path = os.path.join(ROOT, "harness", "rule-log.md")
    try:
        lines = open(path, encoding="utf-8").read().splitlines()
    except OSError:
        return []
    cols, out = None, []
    for n, line in enumerate(lines, 1):
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if cols is None and "日付" in cells:
            cols = cells
            continue
        if cols and re.match(r"\d{4}-\d{2}-\d{2}", cells[0] if cells else ""):
            row = dict(zip(cols, cells))
            row["_line"] = n
            out.append(row)
    return out


def to_standard():
    """標準化チームにまだ渡していない「型」の行"""
    return [r for r in rule_log_rows() if r.get("直す場所") == "型" and not HANDED_RE.search(r.get("対応", ""))]


def standard_draft():
    rows = to_standard()
    version = ""
    try:
        version = open(os.path.join(ROOT, "harness", "tazuna-version"), encoding="utf-8").read().strip()
    except OSError:
        pass
    repo = os.path.basename(ROOT)
    try:
        url = subprocess.run(["git", "-C", ROOT, "remote", "get-url", "origin"], capture_output=True, text=True).stdout.strip()
        repo = re.sub(r"\.git$", "", url.rstrip("/").split("/")[-1]) or repo
    except (OSError, subprocess.SubprocessError):
        pass
    if not rows:
        return "harness/rule-log.md に、標準化チームへまだ渡していない「型」の行はありません。\n"
    return "\n".join([
        f"タイトル: 【案件から】{repo}: 型（tazuna）で直してほしいこと {len(rows)} 件", "",
        "宛先: tazuna のリポジトリ（標準化チーム）の issue。案件のリポジトリには作らない", "",
        "## 案件", "", f"- 案件: {repo}", f"- 使っている tazuna の版: {version or '（harness/tazuna-version がない）'}", "",
        "## 直してほしいこと", "",
        "案件の作業で見つかった、型（スキル・共通の Lint・転記・CI・hooks）の穴。案件のリポジトリでは型のファイルを直せないため、ここで渡す。", "",
        "| 日付 | 内容 | 原因 | 防ぐ層（案） |", "| --- | --- | --- | --- |",
        *[f"| {r.get('日付', '')} | {r.get('内容', '')} | {r.get('原因', '')} | {r.get('防ぐ層', '')} |" for r in rows], "",
        "## 案件での扱い", "",
        "- 直るまでは、案件の中で回避する（PR に「設計書から: 行ID（理由）」で書く、人が確かめる など）。",
        "- 直った版を取り込んだら、rule-log の「対応」を「tazuna vX.Y.Z: 直したファイル」に書き換える。", "",
        "## 渡した後に案件でやること", "",
        "issue を作ったら、harness/rule-log.md の上の行の「対応」に「標準化チームへ: <issue の URL>」と書く"
        "（案内役は、この印がある行をもう案内しない）。", "",
    ])


def standard_todos():
    """rule-log の「型」の行を標準化チームに渡す案内。PR の「ハーネスへのフィードバック」を rule-log に書く案内は feedback_todos"""
    rows = to_standard()
    if not rows:
        return []
    return [Todo(88, "案件リーダー", f"型（tazuna）で直すこと {len(rows)} 件を標準化チームに渡す",
                 "案件のリポジトリでは型のファイル（スキル・共通の Lint・転記・CI・hooks）を直せません。渡さないと、ほかの案件でも同じ穴が残ります（"
                 + "・".join(r.get("内容", "")[:20] for r in rows[:3]) + ("…" if len(rows) > 3 else "") + "）",
                 "python3 scripts/report/next.py --issue 型へ で下書きを作り、tazuna のリポジトリに issue を作る。"
                 "作ったら rule-log の行の「対応」に「標準化チームへ: <URL>」と書く")]


FEEDBACK_HEAD = re.compile(r"^##\s*ハーネスへのフィードバック\s*$")


def feedback_todos(merged):
    """マージ済みの PR の「ハーネスへのフィードバック」に書かれていて、rule-log にまだ PR 番号がないもの"""
    log = ""
    try:
        log = open(os.path.join(ROOT, "harness", "rule-log.md"), encoding="utf-8").read()
    except OSError:
        pass
    left = []
    for num, body in merged or []:
        lines, on = [], False
        for line in (body or "").splitlines():
            if FEEDBACK_HEAD.match(line.strip()):
                on = True
                continue
            if on and line.startswith("## "):
                break
            if on:
                t = re.sub(r"<!--.*?-->", "", line).strip(" -*　")
                if t and not re.fullmatch(r"(なし|特になし|無し|ない|-|なし。)", t):
                    lines.append(t)
        if lines and not re.search(rf"#{num}(?!\d)", log):
            left.append((num, lines[0]))
    if not left:
        return []
    return [Todo(87, "案件リーダー", f"PR のハーネスへのフィードバック {len(left)} 件を rule-log に書く",
                 "書かれたままでは、月次の見直しでも標準化チームへの引き渡しでも拾われません（"
                 + "・".join(f"#{n} {t[:24]}" for n, t in left[:3]) + ("…" if len(left) > 3 else "") + "）",
                 "harness/rule-log.md に1行ずつ書く（内容に PR 番号を入れる）。直す場所は、案件のファイルで直せるなら「案件」、"
                 "型のファイル（base-* スキル・共通の Lint・転記・CI・hooks）なら「型」")]


def main_failed_todo(sha, url):
    """main などへの push の CI が落ちている。いちばん先に片付ける"""
    return Todo(1, "案件リーダー", f"既定のブランチ（main など）の CI が落ちている（{sha}）",
                "単体テストの失敗ならデグレで、ほかの PR も Update branch で同じように落ちます。ミューテーションの下限割れなら、テストが弱い箇所があります"
                + (f"（{url}）" if url else ""),
                "CI が作った issue「【main の失敗】」を見る。デグレなら原因の PR を戻すか直しの PR を最優先で出す。テストが弱いなら、その issue を割り当ててテストを足す")


def prerequisite_notes(req, same, reqs, issues=False):
    """issue の下書きの頭に出す注意（tazuna #75）。
    - 先に要る機能に、テストも issue もない: その機能がないと作れない行は、この issue に入れず、その機能の issue に回す
    - この issue の要件が、開いている issue にも出ている: どちらで作るかを決める
    issues: [(番号, 題, 本文)]。False なら読みに行く（読めなければ、issue の有無は出さない）"""
    if issues is False:
        issues = changes.open_issues(ROOT)
    refs = report.test_refs(ROOT)
    labels = report.req_labels(ROOT)
    try:
        _, need, _ = req_order_full(sorted(reqs))
    except Exception:  # noqa: BLE001  順が出せなくても下書きは出す
        need = {}
    pre = sorted({x for r in same for x in need.get(r, []) if x not in same})
    linked = report.issues_for(sorted(set(pre) | set(same)), labels, issues or [])
    out = []
    missing = [r for r in pre if r not in refs and (issues is not None and r not in linked)]
    if missing:
        out += ["## 先に要る機能（注意）", "",
                "この機能が頼る次の機能に、テストも開いている issue もありません。その機能がないと作れない行は、"
                "この issue の範囲に入れず、その機能の issue に回してください（先にその issue を作る）。", "",
                *[f"- {r} {labels.get(r, '')}".rstrip() for r in missing], ""]
    dup = [r for r in same if r in linked]
    if dup:
        out += ["## 開いている issue と重なる要件（注意）", "",
                "次の要件は、開いている issue にも出ています。どちらで作るかを決め、ここから外すなら完了条件と「対象要件:」から消してください。", "",
                *[f"- {r} {labels.get(r, '')}（#{'・#'.join(map(str, linked[r]))}）" for r in dup], ""]
    return out


def issue_draft(req):
    if req == TO_STANDARD:
        return standard_draft()
    if req == FOUNDATION:
        return foundation_draft()
    if req == "運用":
        return ops_draft()
    reqs, specs = report.requirements(ROOT)
    if req not in reqs:
        return f"{req} は docs/requirements/ にありません。転記が済んでいるか確かめてください。\n"
    f = reqs[req]
    same = sorted(r for r, x in reqs.items() if x == f)
    tasks = sorted({t for _, _, t in report.tasks(ROOT)})
    cat = catalog.load(DESIGN) if os.path.isfile(os.path.join(DESIGN, "ID設計.md")) else None
    mine = tasks
    if cat:
        m = re.match(r"REQ-(\d{2})(\d{3})$", req)
        center = cat.function_of(f"S-{m.group(1)}-{m.group(2)}") if m else None
        import gaps
        uses, _ = gaps.crud(ROOT, DESIGN, cat)
        tables = {t for t, lids in uses.items() if any(cat.function_of(l.split("/")[0]) == center for l in lids)}
        mine = [t for t in tasks if center and (cat.function_of(os.path.basename(t)[:8]) == center
                                                or (cat.instances.get(os.path.basename(t)[:8], {}).get("名前") or "").upper() in tables)]
    schema = sorted(os.path.relpath(p, ROOT) for p in __import__("glob").glob(os.path.join(ROOT, "db", "schema", "*.sql")))
    if cat and tables:  # この機能の CRUD に出てくるテーブルだけ
        schema = [p for p in schema if os.path.splitext(os.path.basename(p))[0].upper() in tables]
    # 共通の書類の「全機能で守る決まり」（業務承認済み）。どの機能も守る
    import transcribe
    rules = [t for t in foundation_tasks(cat)
             if transcribe.RULES_TITLE in open(os.path.join(ROOT, t), encoding="utf-8").read()] if cat else []
    # ほかの PR（土台など）で「機能の範囲」として未対応にし、この機能を名指ししている行
    handed, routed = [], []
    if cat and center:
        rule_ids = set()
        for t in rules:
            body = open(os.path.join(ROOT, t), encoding="utf-8").read()
            m = re.search(r"^## " + re.escape(transcribe.RULES_TITLE) + r"\s*$(.*?)(?=^## |\Z)", body, re.M | re.S)
            rule_ids |= set(re.findall(r"S-\d{2}-\d{3}/D-\d{5}/\d+", m.group(1))) if m else set()
        for lid, (reason, kind, num) in sorted(open_unhandled(merged_bodies()).items()):
            # 書類実体ID・REQ・機能や画面の名前（「退会機能の範囲」）・画面やジョブのID（「J150 の範囲」）で、名指しした機能を拾う
            named = cat.functions_named(reason)
            if kind == "機能" and center in named:
                handed.append(f"- `{lid}` {reason}（PR #{num} から）")
            elif kind == "機能" and (lid in rule_ids or cat.function_of(lid.split("/")[0]) is None) and named - {center}:
                # 共通の書類の行（全機能で守る決まり・作法）のうち、前の PR が仕組みをほかの機能で作ると決めた行。この機能も同じ行き先にそろえる
                routed.append(f"- `{lid}` {reason}（PR #{num} で決めた行き先）")
    warn = prerequisite_notes(req, same, reqs)
    return "\n".join([
        *size_note(len(same) + open_task_count(mine), "要件と作業一覧"),
        *warn,
        f"## やること", "", "（何を作るか・変えるかを1〜2文で）", "",
        "## 完了条件", "",
        f"`{f}` の要件がすべてテストで確かめられ、Lint とテストが通ること。", "",
        *[f"- {r}" for r in same], "",
        "テストは同じファイルの「テスト仕様」の観点から作り、各テストに確かめる要件の `@Tag(\"REQ-xxxxx\")` と、"
        "テスト仕様の行ID `@Tag(\"S-26-xxx/D-xxxxx/n\")` を付ける。既存のテストは消さずに通すこと。", "",
        "PR の本文には次の1行を書く:", "", "```", f"対象要件: {', '.join(same)}", "```", "",
        "## 読むもの", "",
        "1. `AGENTS.md`", f"2. `{f}`（完了条件・テスト仕様・実装するときの条件）",
        *[f"{k}. `{t}`（作業一覧）" for k, t in enumerate(mine, 3)],
        *([f"{3 + len(mine)}. " + "・".join(f"`{s}`" for s in schema) + "（テーブル・列の意味と制約は DDL が正）"] if schema else []),
        *([f"{4 + len(mine)}. " + "・".join(f"`{t}`" for t in rules) + "の「全機能で守る決まり」（業務承認済み。この機能の画面・処理も守る）"] if rules else []),
        f"{4 + len(mine) + (1 if rules else 0)}. 必要に応じて `docs/domain/`、`docs/conventions.md`。`docs/design/` の設計書は背景として読んでよいが、実装とテストの根拠にはしない（下の決まりごと）", "",
        "## 範囲", "", "- 範囲内: （作業一覧のうち、この issue でやるもの）", "- 範囲外: （やらないもの）",
        "- 作業一覧・テスト仕様の行のうち対応しないものは、PR の本文に「未対応: 行ID（理由）」で書く。", "",
        *(["## ほかの PR から回された行", "", "前の PR が「この機能の範囲」として未対応にした行。この issue で作り、PR の本文に「対応: 行ID」と書く。", "",
            *handed, ""] if handed else []),
        *(["## ほかの機能に回してある決まり", "",
            "「全機能で守る決まり」のうち、前の PR が仕組みをほかの機能で作ると決めた行。この機能では作らず、"
            "同じ行き先で「未対応: 行ID（<その機能> の範囲）」と書く（土台の範囲にしない）。", "",
            *routed, ""] if routed else []),
        "## 決まりごと", "",
        "- `docs/requirements/`・`docs/design/ID設計.*`・`docs/domain/invariants.md`・`base-*` スキル・共通 Lint・hooks は編集できない。変えたいときは PR の説明に提案を書く。",
        "- 設計書に書かれていないことは推測で埋めず、PR に質問として書く。",
        *(["- 「全機能で守る決まり」は、土台の仕組みを使って守り、この機能の画面・処理で効いていることをテストで確かめる。「ほかの機能に回してある決まり」に載っている行は、その行き先で未対応にする。それ以外で仕組みがまだなければ、方式設計書の共通化の方針と共通部品の一覧に従う。一覧にある部品と共通の仕組みは「未対応: 行ID（土台の範囲）」、それ以外はその決まりが扱うデータを作る機能（CRUD で作成する機能）の範囲にする。"] if rules else []),
        "- 実装とテストの根拠は、上の要件・作業一覧・DDL と、ID で指された設計書の行だけにする。転記先にない設計書の行を根拠にしたときは、PR の本文に「設計書から: 行ID（理由）」の行で書く。",
        "- PR には実行したコマンドと結果を貼る。", ""])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--local", action="store_true", help="GitHub・GitLab を見ない")
    ap.add_argument("--issue", help="この要件を実装する issue の下書きを出す（REQ-xxxxx）")
    a = ap.parse_args()
    if a.issue:
        sys.stdout.write(issue_draft(a.issue))
        return
    busy = {}
    opened = None
    if not a.local:
        opened = changes.open_changes(ROOT)
        for inst, prs in changes.by_document(opened).items():
            st, shown = changes.state_of(prs)
            busy[inst] = f"{st}（{shown}）"
    todos, facts, cat = local_state(busy, opened)
    rtodos, facts["review_blocked"] = review_todos(opened)  # 点検が片付いていない PR は、レビューを案内しない
    todos = setup_state() + todos + rtodos
    gfacts = {}
    if not a.local:
        t2, gfacts = (gitlab_state if platform() == "gitlab" else github_state)(facts)
        todos += t2
    else:
        gfacts["unlinked"] = facts.get("untested", [])  # GitHub・GitLab を見ないので、テストのない要件をすべて挙げる
    if not a.local:
        todos += owner_todos(gfacts)
    todos += impl_todos(gfacts.get("unlinked", []), facts.get("design_hold"), None if a.local else gfacts.get("foundation"),
                        facts.get("tagless", []))
    if "merged" in gfacts:
        todos += unhandled_todos(open_unhandled(gfacts["merged"]))
        todos += feedback_todos(gfacts["merged"])
    todos += standard_todos()
    todos.sort(key=lambda t: t.rank)

    docs = facts.get("docs", {})
    handoff = False
    if any(t.rank < 0 for t in todos):
        stage = "立ち上げ"
    elif not docs:
        stage = "準備"
    elif facts.get("design_hold"):
        stage = "設計（設計工程の出口の前）"
    elif any(t.rank <= 30 for t in todos):
        stage = "実装・レビュー"
    elif any(t.rank in (35, 40) for t in todos):
        stage = "転記・issue 化"
    elif any(t.rank <= 80 for t in todos):
        stage = "設計"
    elif facts.get("reqs") and facts.get("hardcode_open"):
        stage = f"単体工程の終わりの前（直書きの許可が {facts['hardcode_open']} 件残っている）"
    elif facts.get("reqs"):
        stage, handoff = "単体テストまで完了（結合テストへ引き渡す）", True
    else:
        stage = "止まっているものはありません"
    out = [f"## 今の段階: {stage}", ""]
    if docs:
        out.append(f"- 書類: {len(docs)} 件（完了 {facts.get('done', 0)}"
                   + (f"・（案）あり {facts['proposed']}" if facts.get("proposed") else "") + "）")
        if facts.get("busy"):
            out.append("- 開いている PR で書いている・レビュー中の書類: "
                       + "、".join(f"{i} {v}" for i, v in sorted(facts["busy"].items())))
        un, tl = facts.get("untested", []), facts.get("tagless", [])
        out.append(f"- 要件: {len(facts.get('reqs', {}))} 件（テストなし {len(un)}"
                   + (f"。うち付け忘れの見込み {len(tl)}・手がかりなし {len(un) - len(tl)}" if tl else "") + "）")
    if "prs" in gfacts:
        pr = "MR" if platform() == "gitlab" else "PR"
        out.append(f"- 開いている {pr} {gfacts['prs']} 件・issue {gfacts['issues']} 件")
    if gfacts.get("owners"):
        out.append("- 業務の確認（担当ごとの残り）: " + "、".join(
            f"{who} {left} 行" + ("（期限切れ）" if late else "") for who, left, _, late, _, _ in gfacts["owners"]))
    if "github" in gfacts:
        out.append(f"- GitHub: {gfacts['github']}")
    if "gitlab" in gfacts:
        out.append(f"- GitLab: {gfacts['gitlab']}")
    out += ["", "## 次にやること（上から順に）", ""]
    if handoff:
        rows = facts.get("handoff", [])
        out += ["このリポジトリ（tazuna）の範囲は単体テストまでで、すべての要件にテストがあります。"
                "結合・総合テストは、作る人と試験する人を分けるため、ED・SP から試験チームが別に起こします。次を渡してください。", "",
                f"- 要件 {len(facts['reqs'])} 件。テスト仕様 {facts.get('specs', 0)} 行のうち、単体テストで確かめた {facts.get('specs', 0) - len(rows)} 行",
                "- 単体テストで確かめていないテスト仕様の行" + ("（PR に「未対応」と書いた行。理由はその PR の本文）:" if rows else ": なし")]
        out += [f"  - {lid} {text}（{f}）" for f, lid, text in rows]
        out += ["- 結合・総合テストで見つかった不具合は、このリポジトリの issue に「不具合」のテンプレートで書いてもらう。"
                "ここへ戻る入口で、原因（設計・転記・実装・ハーネス）を切り分けて直す", ""]
    elif not todos:
        out.append("止まっているものはありません。")
    for k, t in enumerate(todos, 1):
        out.append(f"{k}. **{t.what}**（{t.who}）")
        out.append(f"   - なぜ: {t.why}")
        for j, line in enumerate(t.how.splitlines()):
            out.append(f"   - {'どうやって: ' if j == 0 else '　'}{line}")
    sys.stdout.write("\n".join(out) + "\n")


if __name__ == "__main__":
    main()
