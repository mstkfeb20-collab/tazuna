#!/usr/bin/env python3
"""Copilot（GitHub のクラウドのエージェント）の作業を、PR ごとに数える。

  python3 scripts/metrics/copilot_sessions.py owner/repo [--since YYYY-MM-DD] [--markdown]

GitHub は Copilot のトークン数を出さないので、分かる範囲で数える。
- セッション: PR の timeline の copilot_work_started → copilot_work_finished の組（回数と分）
- コミット: PR のコミットのうち Copilot が作ったもの
- 変更行: PR の additions / deletions（人や案内役の push も含む）
premium requests の回数は請求の画面（Billing の Copilot の使用状況）でしか見えない。振り返りでは、その回数を人が写す。
gh（REST）を使う。GraphQL は使わない。
"""
import json
import subprocess
import sys
from datetime import datetime


def api(path):
    out = subprocess.run(["gh", "api", "--paginate", path], capture_output=True, text=True, check=True).stdout
    # --paginate は配列を続けて出すので、つなぐ
    out = out.replace("][", ",")
    return json.loads(out) if out.strip() else []


def ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def main(argv):
    if not argv:
        print(__doc__.strip())
        return 2
    repo, since, md = argv[0], None, "--markdown" in argv
    if "--since" in argv:
        since = argv[argv.index("--since") + 1]
    pulls = api(f"repos/{repo}/pulls?state=all&per_page=100")
    rows = []
    for p in sorted(pulls, key=lambda x: x["number"]):
        if since and p["created_at"][:10] < since:
            continue
        events = api(f"repos/{repo}/issues/{p['number']}/timeline?per_page=100")
        starts = [ts(e["created_at"]) for e in events if e.get("event") == "copilot_work_started"]
        ends = [ts(e["created_at"]) for e in events if e.get("event") == "copilot_work_finished"]
        if not starts:
            continue
        minutes = 0.0
        for s in starts:
            later = [e for e in ends if e >= s]
            if later:
                minutes += (min(later) - s).total_seconds() / 60
        commits = api(f"repos/{repo}/pulls/{p['number']}/commits?per_page=100")
        # Copilot のコミットは、作者が人（割り当てた人）で、本文に Co-authored-by: Copilot が付く
        mine = sum(1 for c in commits if "copilot-swe-agent" in c["commit"]["message"].lower()
                   or "copilot" in ((c.get("author") or {}).get("login", "")).lower())
        detail = api(f"repos/{repo}/pulls/{p['number']}")
        rows.append((p["number"], p["created_at"][:10], p["title"][:40], len(starts), round(minutes), mine,
                     detail.get("additions", 0), detail.get("deletions", 0), "済" if p.get("merged_at") else p["state"]))
    if md:
        print("| PR | 作った日 | 題 | セッション | 分 | Copilot のコミット | +行 | -行 | 状態 |")
        print("| --- | --- | --- | --- | --- | --- | --- | --- | --- |")
        for r in rows:
            print("| #%d | %s | %s | %d | %d | %d | %d | %d | %s |" % r)
    else:
        for r in rows:
            print("\t".join(str(x) for x in r))
    t = [sum(r[i] for r in rows) for i in (3, 4, 5, 6, 7)]
    print(f"\n合計: PR {len(rows)} 本・セッション {t[0]} 回・{t[1]} 分・Copilot のコミット {t[2]}・+{t[3]} -{t[4]} 行")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
