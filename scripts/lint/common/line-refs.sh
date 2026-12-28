#!/usr/bin/env bash
# 設計書の行どうしの参照（「（S-22-012/D-04004/7）」「[6]」）を確かめる（COMMON-022）。中身は line_refs.py、読み方は scripts/design/refs.py。
# PR では DESIGN_BASE_REF に比較元（例 origin/main）を入れると、足した・変えた行が廃止した行・ない行を指すのと、
# 足した・変えたテスト仕様の行が設計書の行を指さないのを止め、変えた行を指す行が変わっていなければ一覧を出す。
source "$(dirname "$0")/../lib.sh"

[ -d "$TAZUNA_ROOT/docs/design" ] || lint_finish

args=("$TAZUNA_ROOT")
[ -n "${DESIGN_BASE_REF:-}" ] && args+=(--base "$DESIGN_BASE_REF")
python3 "$(dirname "$0")/line_refs.py" "${args[@]}" || TAZUNA_LINT_ERRORS=1
lint_finish
