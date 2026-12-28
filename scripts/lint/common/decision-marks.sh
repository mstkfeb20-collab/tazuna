#!/usr/bin/env bash
# 人の決定・承認の印（「（名前 日付 決定 DR-0017）」）を、決定の記録 docs/design/decisions.md と突き合わせる（COMMON-021）。
# 中身は decision_marks.py。PR では DESIGN_BASE_REF に比較元（例 origin/main）を入れると、足した・変えた行の番号のない印を止める。
source "$(dirname "$0")/../lib.sh"

[ -d "$TAZUNA_ROOT/docs/design" ] || lint_finish

args=("$TAZUNA_ROOT")
[ -n "${DESIGN_BASE_REF:-}" ] && args+=(--base "$DESIGN_BASE_REF")
python3 "$(dirname "$0")/decision_marks.py" "${args[@]}" || TAZUNA_LINT_ERRORS=1
lint_finish
