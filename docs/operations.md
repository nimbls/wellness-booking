# Эксплуатация

Сервер и всё, что лежит вне этого репозитория. Сведения проверены 2026-09-22;
непроверенное — в конце файла. Секретов здесь нет и быть не должно.

## Сервер

- `ssh root@203.0.113.10`, вход по ключу. Хост `bow-server`, Ubuntu 24.04, 2 CPU,
  3.8 GiB RAM, диск 30 GB. Облако Selectel. Приватный IP `10.0.0.2` в DNS не ставить.
- Домен `example.com` (+ `www`), HTTPS: Let's Encrypt до 2026-12-01, продление
  автоматическое (certbot, webroot), nginx перечитывает конфиг каждые 6 часов.
- `http://` и обращение по IP — 301 на `https://example.com/`.

## Что развёрнуто

Сайт-заглушка «База здоровья», к этому репозиторию отношения не имеет (см. OQ-21).
Docker Compose в `/opt/base-of-wellness`, git там нет:

| Контейнер | Образ | Роль |
|-----------|-------|------|
| `base-of-wellness-nginx-1` | `nginx:1.27-alpine` | 80 и 443 наружу, TLS, прокси на `app:8000` |
| `base-of-wellness-app-1` | `base-of-wellness-app` (python:3.12-slim) | FastAPI: `GET /` — лендинг, `/brand` — статика, остальное — 302 на `/` |
| `base-of-wellness-certbot-1` | `certbot/certbot` | `certbot renew` раз в 12 часов |

На сервере нет БД, API, миграций, cron, CI и мониторинга.

## Выкатка заглушки

- `app/` и `landing_dummy/` запечены в образ:
  `cd /opt/base-of-wellness && docker compose up -d --build`.
- `nginx/nginx.conf` смонтирован: после правки
  `docker exec base-of-wellness-nginx-1 nginx -s reload`.

## Ловушки

- `certbot/conf/` и архивы в `/root/base-of-wellness-backups/` содержат приватные ключи.
  Не копировать в репозиторий.
- `/root/.cursor/rules/base-of-wellness.mdc` устарел (пишет, что HTTPS нет).
- `/root/AGENTS.md` ссылается на несуществующий `/opt/base-of-wellness/AGENTS.md`.
- `.dockerignore` исключает `*.md`.
- `landing_dummy.before-*` — снимки старых версий лендинга, не используются.
- Хостового nginx нет. Не останавливать контейнеры и не снимать публикацию портов без
  явной просьбы.

## GitHub

- Репозиторий `nimbls/bow-backend`, приватный, личный аккаунт.
- Ruleset для `master` создан, но не действует: в приватном репозитории правила
  применяются только в организации на тарифе GitHub Team. Заработает сам при переходе.
- До тех пор прямой push в `master` запрещает локальный хук `.githooks/pre-push`
  (включается командой из `README.md`). От `--no-verify` он не защищает.

## Вне репозитория, локально

- Бренд-материалы: `C:\test_garbage\base-of-wellness\assets\` (руководство —
  `assets/brand/guide.html`).
- Следы Cursor-сессий: на сервере `/root/.cursor/projects/root/agent-transcripts/`
  (настройка сервера 31.08–03.09), локально
  `C:\Users\User\.cursor\projects\c-test-garbage-base-of-wellness-backend\` (сессия
  16.09, где появился `AGENTS.md`).

## Не проверено

- Что группа безопасности Selectel `bow-security` пускает ровно 22, 80, 443.
- Что DNS `example.com` указывает на `203.0.113.10` напрямую.
- Происхождение пустого анонимного Docker-тома `aadbb27d…`.
