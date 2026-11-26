#!/bin/sh
# SessionStart: включает git-хуки репозитория. Вывод попадает в контекст агента.

cd "${CLAUDE_PROJECT_DIR:-.}" 2>/dev/null || exit 0
git rev-parse --git-dir >/dev/null 2>&1 || exit 0

hooks=$(git config --get core.hooksPath)
if [ -z "$hooks" ]; then
    git config core.hooksPath .githooks &&
        echo "git-хуки включены (core.hooksPath=.githooks)."
elif [ "$hooks" != ".githooks" ]; then
    echo "core.hooksPath=$hooks, ожидается .githooks — git-хуки не действуют. Сообщи оператору, сам не меняй."
fi
exit 0
