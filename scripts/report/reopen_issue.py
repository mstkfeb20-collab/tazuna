"""PR のマージで閉じた issue を、PR の本文に閉じる書き方がなければ開き直すかを決める（tazuna #71）。

GitHub では、Copilot が PR を作るときに issue と結び付ける（Development の欄）。結び付いた issue は、
PR の本文に「Fixes #n」がなくても、マージで閉じる。続きの残る issue が閉じないよう、
閉じたのが PR のマージで、その PR の本文に閉じる書き方（Fixes・Closes・Resolves など）がなければ開き直す。

  gh api graphql ... > closed.json
  python3 scripts/report/reopen_issue.py --issue 195 --repo owner/name --event closed.json
  → 1行目が reopen か keep。reopen のとき、2行目から開き直したときのコメント

.github/workflows/tazuna-reopen.yml から呼ぶ。GitLab の MR には Development の欄の結び付けがないので、GitHub だけで使う。
"""
import argparse
import json
import re
import sys

KEYWORDS = r"(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?)"


def closes_issue(body, number, repo):
    """本文が、この issue を閉じる書き方を含むか（GitHub の閉じるキーワードと同じ形）。"""
    owner_repo = re.escape(repo)
    ref = (r"(?:#%d|%s#%d|https?://github\.com/%s/issues/%d)(?![0-9])"
           % (number, owner_repo, number, owner_repo, number))
    return re.search(r"(?i)(?<![\w-])%s:?[ \t]+%s" % (KEYWORDS, ref), body or "") is not None


def closer(event):
    """GraphQL の答えから、最後に閉じたものを返す（PR でなければ None）。"""
    try:
        nodes = event["data"]["repository"]["issue"]["timelineItems"]["nodes"]
    except (KeyError, TypeError):
        return None
    if not nodes:
        return None
    c = (nodes[-1] or {}).get("closer") or {}
    return c if c.get("__typename") == "PullRequest" else None


def decide(event, number, repo):
    pr = closer(event)
    if pr is None:
        return "keep", "閉じたのが PR のマージではない"
    if not pr.get("merged"):
        return "keep", "PR がマージされていない"
    if closes_issue(pr.get("body"), number, repo):
        return "keep", "PR #%s の本文に閉じる書き方がある" % pr.get("number")
    return "reopen", (
        "PR #%s のマージで閉じましたが、PR の本文にこの issue を閉じる書き方（Fixes #%d など）がないので、開き直しました。\n\n"
        "PR と issue が Development の欄で結び付いていると、本文に書いていなくてもマージで閉じます"
        "（Copilot が PR を作るときに結び付けます）。PR がこの issue の一部だけを作ったときは、このまま続けてください。"
        "この PR で終わりにするときは、この issue を閉じてください（tazuna の .github/workflows/tazuna-reopen.yml）。"
        % (pr.get("number"), number))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--issue", type=int, required=True)
    ap.add_argument("--repo", required=True, help="owner/name")
    ap.add_argument("--event", required=True, help="GraphQL の答えの JSON のファイル")
    a = ap.parse_args(argv)
    with open(a.event, encoding="utf-8") as f:
        event = json.load(f)
    what, text = decide(event, a.issue, a.repo)
    print(what)
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
