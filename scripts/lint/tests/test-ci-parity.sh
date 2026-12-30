#!/usr/bin/env bash
# GitHub（.github/workflows/verify.yml）と GitLab（.gitlab-ci.yml）で、流す自己テストと関門がそろっているかを確かめる。
# 片方にだけ足すと、もう片方で使う案件に新しい Lint の自己テストが届かないため。
set -u
cd "$(dirname "$0")/../../.." || exit 2
pass=0; fail=0
gh=$(grep -oE 'scripts/lint/tests/test-[a-z0-9-]+\.sh|\.github/hooks/tests/test-[a-z0-9-]+\.sh|_tazuna/(eval-gate|test-eval-gate)\.sh' .github/workflows/verify.yml | sort -u)
gl=$(grep -oE 'scripts/lint/tests/test-[a-z0-9-]+\.sh|\.github/hooks/tests/test-[a-z0-9-]+\.sh|_tazuna/(eval-gate|test-eval-gate)\.sh' .gitlab-ci.yml | sort -u)
only_gh=$(comm -23 <(echo "$gh") <(echo "$gl"))
only_gl=$(comm -13 <(echo "$gh") <(echo "$gl"))
if [ -z "$only_gh" ]; then pass=$((pass + 1)); else fail=$((fail + 1)); echo "NG: GitLab で流していない: $only_gh"; fi
if [ -z "$only_gl" ]; then pass=$((pass + 1)); else fail=$((fail + 1)); echo "NG: GitHub で流していない: $only_gl"; fi
# 自己テストのファイルは、どちらかの CI で必ず流す（作っただけで流さないものを残さない）
for f in scripts/lint/tests/test-*.sh; do
  if grep -qxF "$f" <<<"$gh"; then pass=$((pass + 1)); else fail=$((fail + 1)); echo "NG: CI で流していない自己テスト: $f"; fi
done
echo "ci-parity: $pass 件成功 / $fail 件失敗"
[ "$fail" -eq 0 ]
