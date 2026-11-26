# Окружение

## Требования

- ОС: Ubuntu 24.04 LTS.
- Обязательно: `git`, `gh`, `jq`, Python 3.12+, [uv](https://docs.astral.sh/uv/).
- Для интерфейса оператора: Node версии из `frontend/.nvmrc`.
- Для проверки миграций локально: Docker (PostgreSQL 17, команды — `README.md`).

## Разовая настройка после клонирования

```sh
git config core.hooksPath .githooks   # хук SessionStart делает это сам, но без Claude Code — вручную
gh auth login                         # токен: см. ниже
uv sync
```

## Стенды

| Стенд | Где | Агент делает сам и сообщает | Только с вопросом |
|---|---|---|---|
| Разработки | нет | — | — |
| Production | сервер `203.0.113.10` (`docs/operations.md`) | — | Любые команды. Выкатку (Actions → Deploy) запускает только владелец (ADR-0054); `gh workflow run` закрыт `deny` |

Стенда разработки нет: проверка — локально (тесты, PostgreSQL в Docker, `npm run dev` по `README.md`). Скиллы шаблона `deploy-dev` и `release` в проект не перенесены.

## Токен `gh` для агента

Fine-grained personal access token:
- доступ — только к этому репозиторию;
- права — Contents: read/write, Pull requests: read/write, Metadata: read; остальное — нет;
- без прав администратора, без доступа к Secrets, Actions write, Administration.

Причина: клиентские хуки не защищают от `gh api` и `curl` с широким токеном. Токен — единственная граница на стороне агента.

Сейчас (2026-11-26, `gh auth status` на машине разработчика) — классический токен аккаунта `nimbls` со scopes `repo`, `workflow`, `read:org`, `gist`: шире рекомендуемого, ко всем репозиториям. Заменить — решение владельца.

## Защита веток на GitHub

Ruleset для `master` создан, но не действует: в приватном репозитории правила применяются только в организации на тарифе GitHub Team (`docs/operations.md`, «GitHub»). До тех пор запреты держат `.githooks/` и `.claude/settings.json` — оба обходятся.
