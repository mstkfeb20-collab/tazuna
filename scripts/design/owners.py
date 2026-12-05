"""設計書の担当（ID設計.xlsx の書類一覧の「書く人」「確認する人」）を使う。

    python3 scripts/design/owners.py codeowners            # CODEOWNERS の「設計書の担当」の区画を作り直す
    python3 scripts/design/owners.py codeowners --check    # 区画が書類一覧と食い違っていないか（Lint から呼ぶ）
    python3 scripts/design/owners.py proposals             # （案）を確認する人ごとにまとめて表示する（何も変えない）
    python3 scripts/design/owners.py proposals --apply [--due 2026-12-20]
                                                           # 確認する人ごとに「【業務の確認】」の issue を作る・更新する
    python3 scripts/design/owners.py status                # 担当ごとの（案）の残りと期限切れ（案内役も使う）

担当欄には、アカウント（@yamada、グループは @org/team）か、名前（人「山田」・グループ「予約チーム」）を書く。複数なら「、」で区切る。
名前は ID設計.xlsx の担当者シート（名前・種類・アカウント・代表）で引く。アカウントのない名前（シートにない名前も）は、
CODEOWNERS には書かず、issue は担当者を付けずに作る（PR レポートと案内役が「手で割り当てる」と出す）。
グループの issue は代表を担当者にし、本文でグループをメンションする（issue の担当者にはグループを付けられないため）。空の欄は、同じ機能の中心の書類（処理設計書など）の担当を引き継ぐ。
どの書類にも担当がなければ分担しない（CODEOWNERS は触らず、issue も作らない。（案）は設計の PR のコメントで答える）。
どれかに担当があれば分担している。そのときは全部の書類に確認する人が要る（なければ Lint COMMON-009 が止め、--apply もしない）。

CODEOWNERS: .github/CODEOWNERS・.gitlab/CODEOWNERS のうちあるものの末尾に、区画（MARK_BEGIN〜MARK_END）として
「/docs/design/<書類実体ID>_*  @書く人 @確認する人」を書く。後に書いた行が優先されるので、区画は最後に置く。
GitLab の Code Owners は Premium 以上。無料版ではファイルは読まれないので、PR レポート（MR のコメント）が
変わった書類の担当を名指しする（report.py）。

（案）の割り当て: 行は、その書類の「確認する人」に回す。行の中にほかの書類の行ID（S-xx-xxx/D-xxxxx/n）があり、
その書類に確認する人がいれば、最初に出てくるものに回す（共通の書類の（案）を、その業務の担当に回すため）。
issue は確認する人1人に1本（本文の印 tazuna:proposals @アカウント で見つける）。作り直すときは、回答済みのチェック（[x]）を残し、
（案）が外れた行は消す。行がなくなった issue は閉じる。期限は GitHub ではマイルストーン「業務の確認 <日付>」、
GitLab では issue の期限（due_date）に入れる。
"""
import argparse
import datetime
import json
import os
import re
import subprocess
import sys
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.environ.get("TAZUNA_ROOT") or os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "report"))
import catalog  # noqa: E402
import review_record  # noqa: E402

DESIGN = os.path.join(ROOT, "docs", "design")
MARK_BEGIN = "# --- 設計書の担当（ID設計.xlsx の書類一覧から owners.py codeowners が作る。手で直さない）---"
MARK_END = "# --- 設計書の担当ここまで ---"
TITLE = "【業務の確認】{who} の（案）"
MARK = "<!-- tazuna:proposals {who} -->"
NOBODY = "未割り当て"
REF = re.compile(r"(S-\d{2}-\d{3})/D-\d{5}/\d+")
ITEM = re.compile(r"^- \[([ xX])\] `([^`]+)`")


class Who:
    """担当欄の1つ（人・グループ・アカウント）。key は担当欄に書いたままの文字（issue の印に使う）"""

    def __init__(self, key, kind="人", account="", rep=None):
        self.key, self.kind, self.account, self.rep = key, kind, account, rep

    @property
    def group(self):
        return self.kind == "グループ"

    @property
    def assignee(self):
        """issue の担当者にするアカウント（グループは代表）。なければ空（手で割り当てる）"""
        if self.group:
            return self.rep.account if self.rep and not self.rep.group else ""
        return self.account

    @property
    def label(self):
        if self.key.startswith("@"):
            return self.key
        extra = [self.account] if self.account else ["アカウントなし"]
        if self.group and self.rep:
            extra.append(f"代表 {self.rep.label}")
        return f"{self.key}（{'、'.join(extra)}）"

    def __eq__(self, other):
        return isinstance(other, Who) and self.key == other.key

    def __hash__(self):
        return hash(self.key)


def people(design=DESIGN):
    """担当者シート: {名前: 行}"""
    return {r["名前"]: r for r in catalog.load(design).data.get("担当者", []) if r.get("名前")}


def resolve(token, table, depth=0):
    """担当欄の1つを Who にする。@ で始まればアカウント（/ を含めばグループ）。名前は担当者シートで引く（なければ名前だけ）"""
    if token.startswith("@"):
        return Who(token, "グループ" if "/" in token else "人", token)
    r = table.get(token)
    if not r:
        return Who(token)
    acc = ("@" + r["アカウント"].lstrip("@")) if r.get("アカウント") else ""
    kind = "グループ" if r.get("種類") == "グループ" else "人"
    rep = resolve(r["代表"], table, depth + 1) if kind == "グループ" and r.get("代表") and depth < 3 else None
    return Who(token, kind, acc, rep)


def owners(design=DESIGN):
    """{書類実体ID: (書く人の Who のリスト, 確認する人の Who のリスト)}。空の欄は、同じ機能の中心の書類（「機能」の列の書類）から引き継ぐ"""
    cat = catalog.load(design)
    table = people(design)
    own = {inst: ([resolve(t, table) for t in catalog.split(r.get("書く人"))],
                  [resolve(t, table) for t in catalog.split(r.get("確認する人"))])
           for inst, r in cat.instances.items() if r.get("作成") == "書く"}
    out = {}
    for inst, (w, c) in own.items():
        for f in cat.instances[inst]["funcs"]:
            fw, fc = own.get(f, ([], []))
            w, c = w or fw, c or fc
        out[inst] = (w, c)
    return out


def sharing(own):
    """分担しているか（どれかの書類に担当がある）"""
    return any(w or c for w, c in own.values())


def missing(own):
    """分担しているのに、確認する人が決まっていない書類（引き継ぎのあとで）"""
    return sorted(i for i, (_, c) in own.items() if not c) if sharing(own) else []


# ---------------------------------------------------------------- CODEOWNERS

def codeowners_block(design=DESIGN):
    lines = []
    for inst, (writers, checkers) in sorted(owners(design).items()):
        who = list(dict.fromkeys(x.account for x in writers + checkers if x.account))
        if who:
            lines.append(f"/docs/design/{inst}_*".ljust(36) + " " + " ".join(who))
    if not lines:
        return ""
    return "\n".join([MARK_BEGIN, *lines, MARK_END]) + "\n"


def codeowners_files(root=ROOT):
    return [p for p in (os.path.join(root, ".github", "CODEOWNERS"), os.path.join(root, ".gitlab", "CODEOWNERS"))
            if os.path.exists(p)]


def merged(text, block):
    pat = re.compile(re.escape(MARK_BEGIN) + r".*?" + re.escape(MARK_END) + r"\n?", re.S)
    if not block and not pat.search(text):
        return text  # 担当がなく区画もなければ触らない（取り込んだだけの案件の CODEOWNERS を変えない）
    text = pat.sub("", text).rstrip("\n") + "\n"
    return text + ("\n" + block if block else "")


def cmd_codeowners(check=False, root=ROOT, design=DESIGN):
    block = codeowners_block(design)
    bad = []
    for p in codeowners_files(root):
        cur = open(p, encoding="utf-8").read()
        new = merged(cur, block)
        if cur != new:
            if check:
                bad.append(p)
            else:
                with open(p, "w", encoding="utf-8") as fp:
                    fp.write(new)
                print("作り直しました:", os.path.relpath(p, root))
    lost = missing(owners(design))
    if check and lost:
        names = catalog.load(design).instances
        print("ERROR [COMMON-009] docs/design/ID設計.xlsx\n  内容: 分担しているのに、確認する人が決まっていない書類があります: "
              + "、".join(f"{i} {names[i].get('名前', '')}" for i in lost[:10]) + ("…" if len(lost) > 10 else "")
              + "\n  理由: その書類の（案）が誰にも回らず、答えが来ないまま止まります\n"
              "  修正: 書類一覧の「確認する人」にアカウントを書いてください（機能の書類は、同じ機能の中心の書類（処理設計書など）に書けば引き継ぎます）\n"
              "  参照: harness/how-to-develop.md の「分担して進める」", file=sys.stderr)
        bad.append("確認する人")
    for p in [p for p in bad if p != "確認する人"]:
        print(f"ERROR [COMMON-009] {os.path.relpath(p, root)}\n  内容: CODEOWNERS の設計書の担当が、ID設計.xlsx の書類一覧と食い違っています\n"
              "  理由: 書類の担当にレビューの依頼が届かなくなります\n"
              "  修正: python3 scripts/design/owners.py codeowners を実行して、CODEOWNERS も一緒にコミットしてください\n"
              "  参照: scripts/design/owners.py", file=sys.stderr)
    return 1 if bad else 0


# ---------------------------------------------------------------- （案）の割り当て

def assign(props, own):
    """[(行ID, 設計項目, 本文)] → {確認する人の key: [(行ID, 設計項目, 本文)]}, {key: Who}"""
    out, whos = {}, {}
    for lid, item, text in props:
        inst = lid.split("/")[0]
        who = (own.get(inst) or ([], []))[1]
        for ref in REF.findall(text):
            if ref != inst and (own.get(ref) or ([], []))[1]:
                who = own[ref][1]
                break
        key = who[0].key if who else NOBODY  # 未割り当ては、分担していないときか、担当が決まっていないとき
        whos[key] = who[0] if who else Who(NOBODY)
        out.setdefault(key, []).append((lid, item, text))
    return out, whos


def issue_body(who, rows, checked=(), due=""):
    out = [MARK.format(who=who.key), ""]
    if who.group:
        out.append(f"{who.account or who.key} の皆さん、" + (f"代表の {who.rep.label} さんが割り振ってください。" if who.rep else ""))
    out += [f"{who.label} 宛て: 設計書に AI が仮に置いた業務の判断（（案））があります。業務として正しいか確かめてください。", ""]
    if not who.assignee:
        out += ["**この担当にはアカウントがありません。この issue を手で担当者に割り当ててください**"
                "（ID設計.xlsx の担当者シートにアカウント（グループなら代表も）を書けば、次から自動で割り当てます）。", ""]
    if due:
        out += [f"期限: {due}", ""]
    out += ["答え方（このコメント欄に書く。番号は下の一覧の行ID）:",
            "- 正しければ: `それで: 行ID、行ID…`（まとめて `それで: 全部` でもよい）",
            "- 直すなら: `直す: 行ID 正しい内容`",
            "- 決められないなら: `保留: 行ID 理由`（相手と取り決めることなら【業務の決定】の issue にする）",
            "答えた行はチェックを付けてください。設計の相棒が設計書に入れると、この一覧から消えます。", ""]
    doc = None
    for lid, item, text in rows:
        inst = lid.split("/")[0]
        if inst != doc:
            out += ["", f"### {inst}", ""]
            doc = inst
        mark = "x" if lid in checked else " "
        out.append(f"- [{mark}] `{lid}` {item}: {text}")
    return "\n".join(out) + "\n"


class Hub:
    """GitHub（gh api）か GitLab（gitlab.py）の issue を読み書きする"""

    def __init__(self, root=ROOT):
        import changes
        import gitlab
        self.gitlab = gitlab
        self.root = root
        self.kind = changes.platform(root)

    def _gh(self, path, method="GET", data=None):
        cmd = ["gh", "api", "-X", method, path]
        if method == "GET":
            cmd.insert(2, "--paginate")
        try:
            r = subprocess.run(cmd + (["--input", "-"] if data is not None else []), capture_output=True, text=True,
                               cwd=self.root, timeout=60, input=json.dumps(data) if data is not None else None)
        except (OSError, subprocess.TimeoutExpired):
            return None
        if r.returncode != 0:
            print(f"  GitHub: {r.stderr.strip()[:200]}", file=sys.stderr)
            return None
        text = r.stdout.strip().replace("][", ",")
        return json.loads(text) if text else []

    def _gl(self, path, method="GET", data=None):
        return self.gitlab.api(path, method=method, data=data, root=self.root)

    def issues(self):
        """開いている【業務の確認】の issue → [{num, who, body, due, assignees}]"""
        out = []
        if self.kind == "gitlab":
            got = self._gl("projects/:id/issues?state=opened&per_page=100&search=" + urllib.parse.quote("業務の確認"))
            for i in got or []:
                m = re.search(r"tazuna:proposals (.+?) -->", i.get("description") or "")
                if m:
                    out.append({"num": i["iid"], "who": m.group(1), "body": i.get("description") or "", "due": i.get("due_date") or "",
                                "assigned": bool(i.get("assignees"))})
        else:
            got = self._gh("repos/{owner}/{repo}/issues?state=open&per_page=100")
            for i in got or []:
                m = re.search(r"tazuna:proposals (.+?) -->", i.get("body") or "")
                if m and "pull_request" not in i:
                    due = ((i.get("milestone") or {}).get("due_on") or "")[:10]
                    out.append({"num": i["number"], "who": m.group(1), "body": i.get("body") or "", "due": due,
                                "assigned": bool(i.get("assignees"))})
        return None if got is None else out

    def milestone(self, due):
        title = f"業務の確認 {due}"
        for m in self._gh("repos/{owner}/{repo}/milestones?state=open&per_page=100") or []:
            if m.get("title") == title:
                return m["number"]
        m = self._gh("repos/{owner}/{repo}/milestones", "POST", {"title": title, "due_on": f"{due}T23:59:59Z"})
        return (m or {}).get("number")

    def save(self, num, who, body, due=""):
        """who は Who。アカウントのない担当は担当者を付けない（手で割り当てる。更新でも人が付けた担当者は外さない）"""
        title = TITLE.format(who=who.key)
        login = who.assignee.lstrip("@")
        if self.kind == "gitlab":
            data = {"title": title, "description": body}
            if login:
                users = self._gl(f"users?username={login}") or []
                if users:
                    data["assignee_ids"] = [users[0]["id"]]
            if due:
                data["due_date"] = due
            got = self._gl(f"projects/:id/issues/{num}" if num else "projects/:id/issues", "PUT" if num else "POST", data)
            return (got or {}).get("iid")
        data = {"title": title, "body": body}
        if login:
            data["assignees"] = [login]
        if due:
            ms = self.milestone(due)
            if ms:
                data["milestone"] = ms
        got = self._gh(f"repos/{{owner}}/{{repo}}/issues/{num}" if num else "repos/{owner}/{repo}/issues",
                       "PATCH" if num else "POST", data)
        return (got or {}).get("number")

    def close(self, num):
        if self.kind == "gitlab":
            return self._gl(f"projects/:id/issues/{num}", "PUT", {"state_event": "close"})
        return self._gh(f"repos/{{owner}}/{{repo}}/issues/{num}", "PATCH", {"state": "closed", "state_reason": "completed"})


def checked_ids(body):
    return {m.group(2) for m in (ITEM.match(l) for l in body.splitlines()) if m and m.group(1) in "xX"}


def cmd_proposals(apply=False, due="", design=DESIGN, hub=None):
    props = review_record.pending_proposals(design) if catalog.design_files(design) else []
    groups, whos = assign(props, owners(design))
    if not apply:
        for who, rows in sorted(groups.items()):
            print(f"{who}: {len(rows)} 行")
            for lid, item, text in rows[:5]:
                print(f"  {lid} {item}: {text[:60]}")
            if len(rows) > 5:
                print(f"  …ほか {len(rows) - 5} 行")
        if not groups:
            print("（案）はありません")
        return 0
    own = owners(design)
    if not sharing(own):
        print("書類一覧に担当（書く人・確認する人）がないので、issue は作りません。（案）は設計の PR のコメントで答えてください")
        return 0
    if NOBODY in groups:
        lost = sorted({lid.split("/")[0] for lid, _, _ in groups[NOBODY]})
        print("確認する人が決まっていない書類の（案）があるので、issue を作りません: " + "、".join(lost)
              + "\nID設計.xlsx の書類一覧で「確認する人」を書いてから、やり直してください", file=sys.stderr)
        return 1
    hub = hub or Hub()
    have = hub.issues()
    if have is None:
        print("issue を読めません（GitHub は gh にログイン、GitLab は TAZUNA_GITLAB_TOKEN に api のトークン）", file=sys.stderr)
        return 1
    by_who = {i["who"]: i for i in have}
    for who, rows in sorted(groups.items()):
        old = by_who.pop(who, None)
        w = whos[who]
        body = issue_body(w, rows, checked_ids(old["body"]) if old else (), due or (old or {}).get("due", ""))
        hand = "" if w.assignee else "・担当者は手で割り当てる"
        if old and old["body"] == body:
            print(f"{w.label}: 変わりなし（#{old['num']}、{len(rows)} 行{hand}）")
            continue
        num = hub.save(old["num"] if old else None, w, body, due)
        print(f"{w.label}: {'更新' if old else '作成'} #{num}（{len(rows)} 行{hand}）")
    for who, i in by_who.items():  # （案）がなくなった人
        hub.close(i["num"])
        print(f"{who}: （案）がなくなったので #{i['num']} を閉じました")
    return 0


def status(issues, today=None):
    """[(担当, 残りの行数, 期限, 期限切れか, issue 番号, 担当者が付いているか)]"""
    today = today or datetime.date.today().isoformat()
    out = []
    for i in issues:
        left = sum(1 for l in i["body"].splitlines() if (m := ITEM.match(l)) and m.group(1) == " ")
        out.append((i["who"], left, i["due"], bool(i["due"]) and i["due"] < today and left > 0, i["num"], i.get("assigned", True)))
    return sorted(out, key=lambda r: (not r[3], -r[1]))


def cmd_status(hub=None):
    hub = hub or Hub()
    have = hub.issues()
    if have is None:
        print("issue を読めません", file=sys.stderr)
        return 1
    for who, left, due, late, num, assigned in status(have):
        print(f"{who}: 残り {left} 行" + (f"（期限 {due}{'・期限切れ' if late else ''}）" if due else "") + f" #{num}"
              + ("" if assigned else "（担当者なし: 手で割り当てる）"))
    if not have:
        print("【業務の確認】の issue はありません")
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=["codeowners", "proposals", "status"])
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--due", default="", help="回答の期限（YYYY-MM-DD）")
    a = ap.parse_args()
    if a.due and not re.match(r"^\d{4}-\d{2}-\d{2}$", a.due):
        ap.error("--due は YYYY-MM-DD")
    if a.command == "codeowners":
        return cmd_codeowners(a.check)
    if a.command == "proposals":
        return cmd_proposals(a.apply, a.due)
    return cmd_status()


if __name__ == "__main__":
    sys.exit(main())
