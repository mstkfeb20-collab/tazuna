#!/usr/bin/env bash
# すべてのLintチェックを実行する。
#   scripts/lint/run-all.sh          全チェック
#   scripts/lint/run-all.sh --fast   *.slow.sh を除いて実行（hooksから呼ぶ用）
#
# チェックの追加方法:
#   - 汎用チェック（型として配る）     → scripts/lint/common/<名前>.sh
#   - 業務固有チェック（案件ごとに作る） → scripts/lint/domain/<名前>.sh
#   ファイルを置くだけで自動的に実行される。時間がかかるものは <名前>.slow.sh にする。
set -u

cd "$(dirname "$0")/../.." || exit 2
export TAZUNA_ROOT="$PWD"

FAST=0
[ "${1:-}" = "--fast" ] && FAST=1

# 比べる元（DESIGN_BASE_REF）を、CI の PR と同じにそろえる。
# CI は PR のとき比べる元を付けて流し、「PR で変えたもの」を見る確かめ（COMMON-011・021〜024 など）がエラーで止める。
# 手元で付けないと同じ確かめが警告に下がり、エージェントが直さずに終えてしまう（tazuna #72）。
# 指定がなく（空の指定は「付けない」の意味で、そのまま）、GitLab の CI でなく、main 以外のブランチにいて、
# origin/main があるときだけ、origin/main を比べる元にする。
if [ -z "${DESIGN_BASE_REF+x}" ] && [ -z "${GITLAB_CI:-}" ]; then
  branch=$(git symbolic-ref --quiet --short HEAD 2>/dev/null || true)
  if [ -n "$branch" ] && [ "$branch" != "main" ] && [ "$branch" != "master" ] \
     && git rev-parse --verify --quiet origin/main >/dev/null; then
    export DESIGN_BASE_REF=origin/main
    echo "比べる元: origin/main（CI の PR と同じ判定。付けないときは DESIGN_BASE_REF= と空で指定）"
  fi
fi

failed=()
ran=0
for check in scripts/lint/common/*.sh scripts/lint/domain/*.sh; do
  [ -f "$check" ] || continue
  if [ "$FAST" -eq 1 ] && [[ "$check" == *.slow.sh ]]; then
    continue
  fi
  ran=$((ran + 1))
  if ! bash "$check"; then
    failed+=("$check")
  fi
done

echo "----"
if [ "${#failed[@]}" -gt 0 ]; then
  echo "Lint NG: ${#failed[@]}/${ran} 件のチェックが失敗しました" >&2
  for f in "${failed[@]}"; do echo "  - $f" >&2; done
  exit 1
fi
echo "Lint OK: ${ran} 件のチェックをすべて通過しました"
