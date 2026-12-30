#!/usr/bin/env bash
# 参照のように見えて、行の参照の書く形になっていないもの（全角の「／」・空白・桁の違い・「S-20/…」・「、/9」など）を見つける（COMMON-024）。
# 中身は ref_forms.py、決まりは harness/line-refs.md、見分け方は scripts/design/code_refs.py。
# いつもは警告だけ。PR では DESIGN_BASE_REF に比較元（例 origin/main）を入れると、PR で足した・変えた行だけ止める。
source "$(dirname "$0")/../lib.sh"

[ -d "$TAZUNA_ROOT/docs/design" ] || lint_finish

args=("$TAZUNA_ROOT")
[ -n "${DESIGN_BASE_REF:-}" ] && args+=(--base "$DESIGN_BASE_REF")
python3 "$(dirname "$0")/ref_forms.py" "${args[@]}" || TAZUNA_LINT_ERRORS=1
lint_finish
