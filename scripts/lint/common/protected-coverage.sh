#!/usr/bin/env bash
# 型として配るファイル（harness/tazuna-paths.txt）が、エージェントの編集から守られているか（.github/hooks/protected-paths.txt）を確かめる。
# 守られていないと、案件でエージェントが直せてしまい、次の tazuna の取り込みで黙って消える。
source "$(dirname "$0")/../lib.sh"

paths="$TAZUNA_ROOT/harness/tazuna-paths.txt"
prot="$TAZUNA_ROOT/.github/hooks/protected-paths.txt"
[ -f "$paths" ] && [ -f "$prot" ] || lint_finish

while IFS= read -r p; do
  lint_error "COMMON-016" ".github/hooks/protected-paths.txt" \
    "型として配る $p が、エージェントの編集から守られていません" \
    "harness/tazuna-paths.txt にあるファイルは tazuna の取り込みで上書きされます。守られていないと、案件でエージェントが直しても次の取り込みで黙って消えます" \
    "protected-paths.txt に $p（またはそれを含むパターン）を足してください。案件で直したいときは、tazuna にフィードバックして型を直します" \
    "harness/GUIDE.md"
done < <(python3 - "$paths" "$prot" <<'PY'
import sys, re
def lines(p):
    return [l.strip() for l in open(p, encoding="utf-8") if l.strip() and not l.lstrip().startswith("#")]
pats = [re.compile("^" + re.escape(p).replace(r"\*", ".*") + "$") for p in lines(sys.argv[2])]
for d in lines(sys.argv[1]):
    if not any(x.match(d) for x in pats):
        print(d)
PY
)
lint_finish
