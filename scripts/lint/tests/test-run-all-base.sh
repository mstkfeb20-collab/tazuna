#!/usr/bin/env bash
# run-all.sh が、手元の作業ブランチで比べる元（DESIGN_BASE_REF）を CI の PR とそろえるかを確かめる（tazuna #72）。
set -u
cd "$(dirname "$0")/../../.." || exit 2
src="$PWD/scripts/lint/run-all.sh"
pass=0; fail=0
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
mk() {  # $1: 作る場所。origin/main を持つ作業用の複製を作る
  local d="$1"
  mkdir -p "$d/scripts/lint/common" "$d/scripts/lint/domain"
  cp "$src" "$d/scripts/lint/run-all.sh"
  printf '#!/usr/bin/env bash\necho "BASE=[${DESIGN_BASE_REF-unset}]"\n' > "$d/scripts/lint/common/probe.sh"
  git -C "$d" init -q -b main && git -C "$d" -c user.email=t@example.com -c user.name=t commit -q --allow-empty -m init
}
run() { env -u GITLAB_CI "$@" bash scripts/lint/run-all.sh 2>/dev/null | grep -o 'BASE=\[[^]]*\]'; }
check() {  # $1: 名前 $2: 期待 $3: 実際
  if [ "$2" = "$3" ]; then pass=$((pass + 1)); else fail=$((fail + 1)); echo "NG: $1: 期待 $2 / 実際 $3"; fi
}
mk "$tmp/r"; cd "$tmp/r" || exit 2
git update-ref refs/remotes/origin/main HEAD
check "main にいるときは付けない" "BASE=[unset]" "$(run)"
git checkout -q -b copilot/x
check "作業ブランチでは origin/main" "BASE=[origin/main]" "$(run)"
check "空で指定したら付けない" "BASE=[]" "$(run DESIGN_BASE_REF=)"
check "指定はそのまま" "BASE=[origin/dev]" "$(run DESIGN_BASE_REF=origin/dev)"
check "GitLab の CI では付けない" "BASE=[unset]" "$(GITLAB_CI=true bash scripts/lint/run-all.sh 2>/dev/null | grep -o 'BASE=\[[^]]*\]')"
git update-ref -d refs/remotes/origin/main
check "origin/main がなければ付けない" "BASE=[unset]" "$(run)"
echo "run-all-base: $pass 件成功 / $fail 件失敗"
[ "$fail" -eq 0 ]
