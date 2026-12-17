#!/usr/bin/env bash
# 大きくなりすぎたクラスに気づく（警告だけ。止めない）。
# 分け方の指針は docs/architecture.md の「分け方の指針」。
source "$(dirname "$0")/../lib.sh"

MAX_LINES="${TAZUNA_CLASS_MAX_LINES:-400}"
dir="$TAZUNA_ROOT/src/main/java"
[ -d "$dir" ] || lint_finish

while IFS= read -r f; do
  lines=$(wc -l < "$f")
  if [ "$lines" -gt "$MAX_LINES" ]; then
    rel="${f#"$TAZUNA_ROOT"/}"
    lint_warn "COMMON-015" "$rel" \
      "${lines} 行あります（目安 ${MAX_LINES} 行）。業務の決まりは domain に、application はユースケースごとに、Controller は画面ごとに分けられないかを PR で検討してください。分けない理由があれば PR の本文に書く（docs/architecture.md の「分け方の指針」）"
  fi
done < <(find "$dir" -name '*.java' | sort)
lint_finish
