# Эксплуатация

Сервер и всё, что лежит вне этого репозитория. Сведения проверены 2026-10-08;
непроверенное — в конце файла. Секретов здесь нет и быть не должно.

## Сервер

- `ssh bow-admin@203.0.113.10`, вход по ключу, root — через `sudo` (без пароля). Хост `bow-server`, Ubuntu 24.04, 2 CPU,
  3.8 GiB RAM, диск 30 GB. Облако Selectel. Приватный IP `10.0.0.2` в DNS не ставить.
- Домен `example.com` (+ `www`), HTTPS: Let's Encrypt до 2026-12-01, продление
  автоматическое (certbot, webroot), nginx перечитывает конфиг каждые 6 часов.
- `http://` и обращение по IP — 301 на `https://example.com/`.

## Защита сервера

- Снаружи слушают только 22, 80, 443 (`ss -tlnp`). Postgres и API наружу не опубликованы.
- SSH: только ключи, пароли выключены. Вход под `root` закрыт, X11 выключен —
  `/etc/ssh/sshd_config.d/10-bow.conf` (копия — `deploy/ssh/`). Входят `bow-admin`
  (администратор, sudo без пароля — `/etc/sudoers.d/bow-admin`) и `deploy` (выкатка).
  Ключ `bow-admin` отдельный, создан 2026-10-08, у владельца —
  `~/.ssh/bow_admin`, отпечаток `SHA256:<отпечаток>`.
- Попытка войти под `root` — отказ, и fail2ban считает её неудачной: программа, которая
  ещё ходит под `root`, за 5 попыток забанит свой адрес на час.
- fail2ban 1.0.2, правило `sshd` — `/etc/fail2ban/jail.d/bow-sshd.local` (копия —
  `deploy/fail2ban/`): 5 неудачных попыток за 10 минут — бан на 1 час (nftables).
  Подбор паролей к SSH идёт постоянно: больше тысячи строк в сутки. Состояние — `fail2ban-client status sshd`, снять бан —
  `fail2ban-client set sshd unbanip <IP>`.
- В Ubuntu 24.04 служба называется `ssh.service`, а фильтр `sshd` по умолчанию читает
  журнал `sshd.service` и ничего не видит. Поэтому `journalmatch` в `bow-sshd.local`
  указан явно — не удалять.
- Автоматические обновления безопасности включены (`unattended-upgrades`).
- fail2ban, правило `bow-api-401` (копия — `deploy/fail2ban/`): 10 ответов 401 от API за
  10 минут — бан на 1 час на все порты. Лог — `bow/nginx-log/api-401.log`, в нём только
  ответы 401; ротация — `/etc/logrotate.d/bow-nginx`. Бан стоит в цепочке
  `f2b-forward` (хук `forward`): порты 80 и 443 публикует Docker, через `input` пакеты
  к ним не идут. Снять бан — `fail2ban-client set bow-api-401 unbanip <IP>`.
- Обе цепочки fail2ban — в таблице `nft list table inet f2b-table`, создаются при
  первом бане. У `bow-api-401` цепочка своя: хук общей `f2b-chain` (`input`) не меняется.
- Копии конфигов до подключения fail2ban к nginx —
  `/root/base-of-wellness-backups/*.20261008T033416Z`.

## Что развёрнуто

Docker Compose в `/opt/base-of-wellness`, git там нет. Лендинг-заглушка к этому
репозиторию отношения не имеет. Модуль подключён через `include` из `bow/compose.yaml`
(ADR-0045, ADR-0054, `deploy/README.md`):

| Контейнер | Образ | Роль |
|-----------|-------|------|
| `base-of-wellness-nginx-1` | `nginx:1.27-alpine` | 80 и 443 наружу, TLS; `/app/` — статика интерфейса, `/api/` — `api:8000`, остальное — `app:8000` |
| `base-of-wellness-app-1` | `base-of-wellness-app` (python:3.12-slim) | Лендинг: `GET /`, `/brand` — статика, остальное — 302 на `/` |
| `base-of-wellness-certbot-1` | `certbot/certbot` | `certbot renew` раз в 12 часов |
| `base-of-wellness-api-1` | `ghcr.io/nimbls/bow-backend:<коммит>` | API операторов, сети `bow-edge` и `bow-db` |
| `base-of-wellness-postgres-1` | `postgres:17` | БД `bow`, том `postgres-data`, только сеть `bow-db` |
| `base-of-wellness-livekit-1` | `livekit/livekit-server:v1.13.11` | Видеозвонки (ADR-0065): одна сеть `bow-rtc` (nginx и API, не internal — ответы по UDP идут через её NAT); наружу UDP 7882, TCP 7881, UDP 3478, TCP 5349 (TURN по TLS) |

- Интерфейс оператора — `https://example.com/app/`, API — `/api/v1`.
- Окружение API и пароль БД — `bow/api.env`, `bow/postgres.env` (600, root).
- Операторы и токены — в БД, таблицы `operators` и `operator_tokens` (ADR-0063).
  Команды — из `/opt/base-of-wellness`, вывод в терминал:
  - новый оператор: `docker compose run --rm -T api python -m base_of_wellness_api
    invite-operator` печатает ссылку на 72 часа (`--hours N`, до 168). Ссылку передать
    сотруднику, он сам вводит ФИО и телефон и сразу входит;
  - список: `... list-operators`; выключить и отозвать токены: `... revoke-operator <id>`,
    действует сразу, без перезапуска API;
  - перенос прежних токенов из `BOW_OPERATOR_TOKENS`: `... import-operator-tokens`,
    повтор безопасен; после переноса переменную из `bow/api.env` удалить.
- cron — `/etc/cron.d/bow` = `deploy/cron/bow` (перенесён 2026-11-08): `generate-slots`
  в 00:20 UTC (ADR-0061), `mark-overdue` в :05 каждого часа, `purge-access-log` в
  03:40 UTC, вывод — `journalctl -t bow-cron`.
- Ежедневный дамп БД — `/usr/local/sbin/bow-backup` из `/etc/cron.d/bow-backup` в
  23:50 UTC, в `bow/backups/daily/`, последние 14; вывод — `journalctl -t bow-backup`.
  Скрипт вне репозитория, поставлен 2026-11-08.
- Дампы БД перед каждой выкаткой — `bow/backups/`, последние 10. Во внешнее хранилище
  не копируются.
- Мониторинга нет.

## Видеозвонки

LiveKit (ADR-0065), запущен 2026-11-17, сервис `bow/compose.yaml`. Включено
2026-11-17: сертификат `rtc`, nginx `bow/nginx/bow-rtc.conf`, `BOW_LIVEKIT_*` в
`bow/api.env`, TURN по TLS на 5349. Копии до включения — `*.bak-20261117` рядом с
файлами, корневой `docker-compose.yml` с LiveKit — `docker-compose.yml.with-livekit-20261117`.

- Конфиг — `bow/livekit/livekit.yaml` (= `deploy/livekit/livekit.yaml`), ключ и секрет —
  `bow/livekit/keys.env` (600). Те же ключ и секрет — в `bow/api.env`
  (`BOW_LIVEKIT_API_KEY`, `BOW_LIVEKIT_API_SECRET`), там же `BOW_LIVEKIT_URL=wss://rtc.example.com`
  и `BOW_LIVEKIT_API_URL=http://livekit:7880`. Без них API работает, видеозвонки
  отвечают 503.
- `bow-deploy` конфиг LiveKit не копирует: после правки `deploy/livekit/livekit.yaml`
  скопировать его в `bow/livekit/` (копия `.bak-ГГГГММДД`) и
  `docker compose restart livekit` — идущие звонки переподключатся.
- Сервер за NAT Selectel (`eth0` = `10.0.0.2`): внешний адрес задан в конфиге
  (`rtc.node_ip`), а не определяется по STUN.
- **Группа безопасности Selectel** `bow-security` (панель → Облачная платформа → Группы
  безопасности) пропускает только перечисленные порты: TCP 22, 80, 443, 7881, 5349,
  UDP 7882, 3478 (открыты 2026-11-17). Новый порт без правила там не дойдёт до сервера.
- Поддомен `rtc.example.com` (A → 203.0.113.10) — сигналинг через nginx
  (`bow/nginx/bow-rtc.conf`) и TURN по TLS. Сертификат — certbot webroot, как у
  основного домена. LiveKit читает сертификат TURN только при запуске: cron
  (`deploy/cron/bow`) перезапускает его в 01:30 UTC, если сертификат продлён за сутки.
  В контейнер смонтированы только `live/` и `archive/` домена `rtc`.
- `/etc/sysctl.d/90-livekit.conf` — `net.core.rmem_max`/`wmem_max = 5000000`, буферы UDP
  по совету LiveKit (иначе предупреждение в логе).
- Логи — `docker compose logs livekit`. Память — ~15 МБ в простое, лимит 512 МБ.
- Роль владельца (ADR-0064): `docker compose run --rm -T api python -m
  base_of_wellness_api set-operator-role <id> owner`; id — из `list-operators`.

## Выкатка модуля

- Actions → Deploy → Run workflow (ADR-0054). CI заходит пользователем `deploy`: пароль
  заблокирован, ключ в `authorized_keys` ограничен `/usr/local/bin/bow-deploy-ssh`,
  sudo — только `/usr/local/sbin/bow-deploy`.
- Секреты репозитория — `DEPLOY_SSH_KEY`, `DEPLOY_KNOWN_HOSTS`, переменная — `DEPLOY_HOST`.
- Изменения в `deploy/` переносятся на сервер руками. Откат — `deploy/README.md`.

## Выкатка заглушки

- `app/` и `landing_dummy/` запечены в образ:
  `cd /opt/base-of-wellness && docker compose up -d --build app`.
- `nginx/nginx.conf` смонтирован: после правки
  `docker exec base-of-wellness-nginx-1 nginx -s reload`. В блоке на 443 стоит
  `include /etc/nginx/bow/locations.conf` — не удалять.

## Ловушки

- `certbot/conf/` и архивы в `/root/base-of-wellness-backups/` содержат приватные ключи.
  Не копировать в репозиторий.
- `bow/*.env`, `bow/backups/` и `/root/bow-operator-tokens.txt` — пароль БД, токены и
  данные клиентов. Не копировать в репозиторий. Ссылка-приглашение — тоже секрет, пока
  не принята или не истекла.
- Копии конфигов до подключения модуля — `/root/base-of-wellness-backups/*.20261008T020921Z`.
- `/root/bow-setup/` — файлы первой установки модуля, больше не нужны.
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
- До тех пор коммит и push в `master`, force-push и удаление веток запрещают
  локальные хуки `.githooks/` (включаются командой из `README.md`, в сессии Claude Code —
  хуком `SessionStart`) и `deny` в `.claude/settings.json`. От `--no-verify` хуки не
  защищают.

## Вне репозитория, локально

- Бренд-материалы: `C:\test_garbage\base-of-wellness\assets\` (руководство —
  `assets/brand/guide.html`).
- Следы Cursor-сессий: на сервере `/root/.cursor/projects/root/agent-transcripts/`
  (настройка сервера 31.08–03.09), локально
  `C:\Users\User\.cursor\projects\c-test-garbage-base-of-wellness-backend\` (сессия
  16.09, где появился `AGENTS.md`).

## Если начнётся DDoS-атака

Решение владельца 2026-10-08: платную защиту подключать только при атаке. Цены
сверены 2026-10-08 по открытым страницам, перед покупкой уточнить.

- От атак сетевого уровня (L3–L4) Selectel защищает бесплатно. От потока HTTP-запросов
  (L7) не защищает.
- Защиту L7 даёт DDoS-Guard «Защита сайта»: Basic около 8 000 ₽/мес, Normal около
  20 000 ₽/мес. Через партнёров Selectel — от ~2 600 ₽/мес. Cloudflare не подходит:
  российские провайдеры его замедляют.
- Порядок действий:
  1. Подключить защиту.
  2. Перевести DNS `example.com` на её адреса.
  3. Сменить публичный IP сервера: `203.0.113.10` уже известен, по нему защиту можно
     обойти.
  4. В группе безопасности пустить 80 и 443 только с адресов защиты.
  5. В nginx брать IP клиента из заголовка защиты, `FORWARDED_ALLOW_IPS` не менять.

## Не проверено

- Что группа безопасности Selectel `bow-security` пускает ровно 22, 80, 443.
- Что DNS `example.com` указывает на `203.0.113.10` напрямую.
- Происхождение пустого анонимного Docker-тома `aadbb27d…`.
