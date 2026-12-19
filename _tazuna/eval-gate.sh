#!/usr/bin/env bash
# 評価の関門（tazuna 本体だけで使う。案件では _tazuna/ ごと消える）。
#   bash _tazuna/eval-gate.sh
# 点検のスキル・エージェント・型を、最後に評価を回した後で変えていたら失敗する。
# 動く場所は3つ: PR の CI（verify.yml。変えた PR の中で評価を回させる）・タグの CI（tazuna-tag.yml。念のため）・release.sh。
# 評価を回すのは、スキル・エージェント・型を変えた PR の書き手。同じ PR に runs/日付/（result.tsv・score.txt・commit.txt）を入れる。
# 回し方は各 eval/README.md。どうしても飛ばすときは TAZUNA_EVAL_GATE="skip: 理由"（PR では本文に「評価の関門: skip: 理由」の行）。
set -uo pipefail
cd "$(git rev-parse --show-toplevel)"

eval_gate() {
  local name="$1"; shift
  local runs="_tazuna/$name/eval/runs" last commit
  local spec=("$@" "_tazuna/$name/eval" ":(exclude)$runs" ":(exclude)_tazuna/$name/eval/README.md")
  last=$(ls -1 "$runs" 2>/dev/null | grep -E '^[0-9]{4}-[0-9]{2}-[0-9]{2}' | sort | tail -1)
  if [ -z "$last" ]; then echo "評価 $name: まだ一度も回していません（$runs）"; return 1; fi
  commit=""
  [ -f "$runs/$last/commit.txt" ] && commit=$(tr -d '[:space:]' < "$runs/$last/commit.txt")
  if [ -n "$commit" ] && git cat-file -e "$commit^{commit}" 2>/dev/null; then
    if ! git diff --quiet "$commit" HEAD -- "${spec[@]}"; then
      echo "評価 $name: 最後の評価（$last、${commit:0:7}）の後に、次が変わっています。回し直してください:"
      git diff --stat "$commit" HEAD -- "${spec[@]}" | sed 's/^/    /' | tail -6
      return 1
    fi
  else
    # commit.txt がない・そのコミットが手元にない（squash で消えたなど）ときは日付で比べる
    local changed; changed=$(git log -1 --format=%cs -- "${spec[@]}")
    if [[ "$changed" > "${last:0:10}" ]]; then echo "評価 $name: 最後の評価（$last）の後（$changed）に変わっています。回し直してください（runs に commit.txt も置く）"; return 1; fi
  fi
  echo "評価 $name: OK（最後の評価 $last）"
}

ng=0
eval_gate design-review .github/skills/base-design-review .github/agents/design-check.agent.md || ng=1
eval_gate tech-review .github/skills/base-tech-review .github/agents/tech-check.agent.md || ng=1
eval_gate id-design docs/design/ID設計.xlsx scripts/design/catalog.py scripts/design/transcribe.py || ng=1
if [ "$ng" = 1 ]; then
  case "${TAZUNA_EVAL_GATE:-}" in
    skip:*) echo "評価の関門を飛ばします（${TAZUNA_EVAL_GATE}）"; exit 0;;
  esac
  echo "評価の関門で止めました。点検のスキル・エージェント・型を変えた PR の中で評価を回し、runs/日付/ を同じ PR に入れてください（回し方は各 eval/README.md）。" >&2
  exit 1
fi
