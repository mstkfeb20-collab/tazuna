#!/usr/bin/env bash
# harness/rule-log.md の「防ぐ層」「直す場所」の列を決められた値にそろえ、月次で集計し、型の行を標準化チームに渡せるようにする。
# 列の位置は見出しの行で読む（「直す場所」の列がない古い表もそのまま通す）。
source "$(dirname "$0")/../lib.sh"

file="$TAZUNA_ROOT/harness/rule-log.md"
[ -f "$file" ] || lint_finish

n=0; layer_col=0; place_col=0
while IFS= read -r line; do
  n=$((n + 1))
  if [ "$layer_col" -eq 0 ] && [[ "$line" =~ ^\|.*日付.*防ぐ層 ]]; then
    IFS='|' read -ra cells <<< "$line"
    for i in "${!cells[@]}"; do
      c=$(echo "${cells[$i]}" | sed 's/^[ \t]*//; s/[ \t]*$//')
      [ "$c" = "防ぐ層" ] && layer_col=$i
      [ "$c" = "直す場所" ] && place_col=$i
    done
    continue
  fi
  # 表の行のうち、日付で始まるものだけを対象にする
  [[ "$line" =~ ^\|[[:space:]]*[0-9]{4}-[0-9]{2}-[0-9]{2} ]] || continue
  [ "$layer_col" -gt 0 ] || layer_col=4
  IFS='|' read -ra cells <<< "$line"
  layer=$(echo "${cells[$layer_col]}" | sed 's/^[ \t]*//; s/[ \t]*$//')
  if ! [[ "$layer" =~ ^(設計|Lint|テスト|実行検証|文章|hooks)$ ]]; then
    lint_error "COMMON-005" "harness/rule-log.md:$n" \
      "防ぐ層 '$layer' は使えない値です" \
      "層の名前がそろっていないと、metrics.md で『文章の割合』を集計できません" \
      "設計・Lint・テスト・実行検証・文章・hooks のどれかにしてください" \
      "harness/GUIDE.md#ミスが起きたとき"
  fi
  if [ "$place_col" -gt 0 ]; then
    place=$(echo "${cells[$place_col]}" | sed 's/^[ \t]*//; s/[ \t]*$//')
    if ! [[ "$place" =~ ^(案件|型)$ ]]; then
      lint_error "COMMON-005" "harness/rule-log.md:$n" \
        "直す場所 '$place' は使えない値です" \
        "型（tazuna）で直す行を見分けられないと、標準化チームに渡す下書き（next.py --issue 型へ）に載りません" \
        "案件のファイルで直せるなら「案件」、base-* スキル・共通の Lint・転記・レポート・CI・hooks なら「型」にしてください" \
        "harness/rule-log.md の先頭の説明"
    fi
  fi
done < "$file"
lint_finish
