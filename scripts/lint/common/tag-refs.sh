#!/usr/bin/env bash
# テストの @Tag が、廃止した行・ない行を指していないか（COMMON-023）。中身は tag_refs.py、読み方は scripts/design/code_refs.py。
# いつもは警告だけ。PR では DESIGN_BASE_REF に比較元（例 origin/main）を入れると、PR で変えたテストのファイルの @Tag だけ止める
# （設計を先に直し、実装が後から追う。設計の PR では止めない）。
source "$(dirname "$0")/../lib.sh"

[ -d "$TAZUNA_ROOT/docs/design" ] || lint_finish

args=("$TAZUNA_ROOT")
[ -n "${DESIGN_BASE_REF:-}" ] && args+=(--base "$DESIGN_BASE_REF")
python3 "$(dirname "$0")/tag_refs.py" "${args[@]}" || TAZUNA_LINT_ERRORS=1
lint_finish
