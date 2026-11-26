#!/bin/sh
# Режим Б скилла orchestrate: каждый этап плана — отдельная сессия `claude -p`.
# Запуск из корня репозитория: sh .claude/skills/orchestrate/run-stages.sh <слаг>
# Разрешения сессии этапа: правка файлов + правила из ALLOWED_TOOLS (через `;`)
# + allow из .claude/settings.json. Всё, что требует подтверждения (`ask`), в -p отклоняется.
set -eu

slug=${1:?usage: run-stages.sh <слаг>}
dir=".work/$slug"
plan="$dir/plan.md"
[ -f "$plan" ] || { echo "Нет $plan" >&2; exit 1; }

ALLOWED_TOOLS=${ALLOWED_TOOLS:-"Bash(git add:*);Bash(git commit:*);Bash(git switch:*);Bash(git push:*);Bash(git merge:*);Bash(git rebase:*);Bash(gh pr create:*);Bash(gh pr edit:*);Agent"}

# Первый несделанный этап: «номер статус».
next_stage() {
  awk '/^## Этап [0-9]+/ { n = $3; sub(/:.*/, "", n) }
       /^- Статус:/ && n != "" { s = $0; sub(/^- Статус: */, "", s)
                                 if (s != "сделан") { print n, s; exit } }' "$plan"
}

stage_status() {
  awk -v want="$1" '/^## Этап [0-9]+/ { n = $3; sub(/:.*/, "", n) }
       n == want && /^- Статус:/ { sub(/^- Статус: */, ""); print; exit }' "$plan"
}

while :; do
  next=$(next_stage)
  [ -n "$next" ] || { echo "Все этапы сделаны."; exit 0; }
  n=${next%% *}
  status=${next#* }
  [ "$status" = "ждёт" ] || { echo "Этап $n: статус «$status». Разберите в обычной сессии и верните «ждёт»."; exit 1; }

  echo "=== Этап $n ==="
  # Каждое правило — отдельный аргумент; set -f — без раскрытия `*`.
  set -f
  old_ifs=$IFS; IFS=';'
  # shellcheck disable=SC2086
  set -- $ALLOWED_TOOLS
  IFS=$old_ifs; set +f
  claude -p "Выполни этап $n плана $plan по скиллу orchestrate, раздел «Режим Б»." \
    --permission-mode acceptEdits --allowedTools "$@" \
    || echo "claude -p завершился с ошибкой."

  handoff=$(printf '%s/handoff/%02d.md' "$dir" "$n")
  if [ -f "$handoff" ]; then cat "$handoff"; else echo "Нет $handoff"; fi

  status=$(stage_status "$n")
  [ "$status" = "сделан" ] || { echo "Этап $n: статус «$status». Остановка."; exit 1; }

  printf 'Enter — следующий этап, Ctrl+C — стоп. '
  read -r _
done
