# Выкатка на сервер

Как устроено — ADR-0054. Сервер — `docs/operations.md`. Секретов здесь нет; пароли и
токены живут только на сервере, в `bow/*.env` с правами `600`.

## Что где на сервере

```
/opt/base-of-wellness/
  docker-compose.yml        Compose заглушки: include модуля, nginx с томами модуля
  nginx/nginx.conf          include /etc/nginx/bow/locations.conf в server на 443
  bow/
    compose.yaml            deploy/compose.yaml
    livekit/                livekit.yaml = deploy/livekit/; keys.env — ключ LiveKit (600)
    release.env             BOW_TAG=<хэш коммита> — пишет bow-deploy
    api.env                 BOW_* для API
    postgres.env            POSTGRES_PASSWORD
    nginx/                  deploy/nginx/*.conf
    nginx-log/              api-401.log — ответы 401 от API для fail2ban
    ui/releases/<хэш>/app/  статика интерфейса, ui/current — ссылка на выкаченную
    backups/                дампы БД перед каждой выкаткой, последние 10
/usr/local/sbin/bow-deploy      deploy/bow-deploy, root:root 755
/usr/local/bin/bow-deploy-ssh   deploy/bow-deploy-ssh, root:root 755
/etc/sudoers.d/bow-deploy       deploy ALL=(root) NOPASSWD: /usr/local/sbin/bow-deploy
/etc/cron.d/bow                 deploy/cron/bow
/etc/fail2ban/jail.d/bow-*.local     deploy/fail2ban/jail.d/
/etc/fail2ban/filter.d/bow-*.conf    deploy/fail2ban/filter.d/
/etc/logrotate.d/bow-nginx      deploy/logrotate/bow-nginx
/etc/ssh/sshd_config.d/10-bow.conf  deploy/ssh/10-bow.conf
/etc/sudoers.d/bow-admin        bow-admin ALL=(ALL) NOPASSWD:ALL
```

## Первая установка

1. PR слит, workflow `Deploy` собрал образ для коммита из `master`.
2. Каталог `bow/`: `compose.yaml`, `nginx/`, `release.env` с хэшем этого коммита,
   `api.env` и `postgres.env`:

   ```
   # postgres.env
   POSTGRES_PASSWORD=<случайный, 32+ символов>

   # api.env
   BOW_DATABASE_URL=postgresql+asyncpg://bow:<тот же пароль>@postgres:5432/bow
   BOW_TIMEZONE=<пояс центра>
   BOW_INQUIRY_PROCESSING_DAYS=<срок обработки заявки, ADR-0008>
   ```

   Токенов в `api.env` нет: операторы регистрируются по приглашению (ADR-0063,
   `docs/operations.md`).

3. `docker-compose.yml`:

   ```yaml
   include:
     - path: bow/compose.yaml
       env_file: bow/release.env

   services:
     nginx:
       volumes:
         # к существующим
         - ./bow/nginx/bow-http.conf:/etc/nginx/conf.d/bow-http.conf:ro
         - ./bow/nginx/bow-locations.conf:/etc/nginx/bow/locations.conf:ro
         - ./bow/ui:/srv/bow-ui:ro
         - ./bow/nginx-log:/var/log/bow-nginx
       networks:
         - default
         - bow-edge
   ```

   Перед применением: `docker compose config` без ошибок.
4. `nginx/nginx.conf`: в `server` на 443 после `set $upstream_app` —
   `include /etc/nginx/bow/locations.conf;`. Проверка — `nginx -t` в контейнере.
5. Пользователь и ключ:

   ```
   useradd --create-home --shell /bin/bash deploy && passwd -l deploy
   # ~deploy/.ssh/authorized_keys, 600, владелец deploy:
   restrict,command="/usr/local/bin/bow-deploy-ssh" ssh-ed25519 AAAA... github-deploy
   ```

   Скрипты, sudoers (`visudo -cf`) и cron — по таблице выше.
6. fail2ban: `apt-get install fail2ban`, файлы `deploy/fail2ban/` и `deploy/logrotate/`
   по таблице выше, `mkdir bow/nginx-log`, `systemctl restart fail2ban`. Проверка —
   `fail2ban-client status`: правила `sshd` и `bow-api-401`.
7. GitHub, Settings → Secrets and variables → Actions:
   - секрет `DEPLOY_SSH_KEY` — закрытый ключ к строке из п. 5;
   - секрет `DEPLOY_KNOWN_HOSTS` — `ssh-keyscan 203.0.113.10`, сверенный с
     `/etc/ssh/ssh_host_ed25519_key.pub` на сервере;
   - переменная `DEPLOY_HOST` — `203.0.113.10`.
8. Actions → Deploy → Run workflow. Затем `docker compose up -d nginx`: nginx
   пересоздаётся с новыми томами и сетью.

## Видеозвонки (ADR-0065)

Один раз, вместе с первой выкаткой коммита с видеозвонками. До этого LiveKit работает
сервисом корневого `docker-compose.yml` (`docs/operations.md`).

1. DNS: A `rtc` → 203.0.113.10. Фаервол Selectel: UDP 7882, TCP 7881, UDP 3478,
   TCP 5349.
2. `bow/livekit/`: `livekit.yaml` из `deploy/livekit/`, `keys.env` (600):

   ```
   LIVEKIT_KEYS=API<12 hex>: <случайный секрет, 48 символов>
   ```

   Уже есть в `/opt/base-of-wellness/livekit/` — перенести.
3. `bow/compose.yaml` — из `deploy/compose.yaml` (сервис `livekit`, сеть `bow-rtc`).
   Сервис `livekit` из корневого `docker-compose.yml` убрать. `docker compose config`
   без ошибок.
4. `bow/api.env`:

   ```
   BOW_LIVEKIT_URL=wss://rtc.example.com
   BOW_LIVEKIT_API_URL=http://livekit:7880
   BOW_LIVEKIT_API_KEY=<ключ из keys.env>
   BOW_LIVEKIT_API_SECRET=<секрет из keys.env>
   # по умолчанию 24, 120 и 10 (клиентов в групповом звонке, ADR-0067)
   BOW_CALL_LINK_TTL_HOURS=24
   BOW_CALL_MAX_MINUTES=120
   BOW_CALL_GROUP_SIZE=10
   ```

5. nginx: server-блок `:80` из `bow-rtc.conf` → `nginx -s reload` → сертификат:
   `docker compose run --rm --entrypoint certbot certbot certonly --webroot -w
   /var/www/certbot -d rtc.example.com --key-type ecdsa`. Затем `bow-rtc.conf`
   целиком — томом `./bow/nginx/bow-rtc.conf:/etc/nginx/conf.d/bow-rtc.conf:ro` в
   `docker-compose.yml` — и новый `bow-locations.conf` (CSP для `wss://rtc…`).
   Конфиги смонтированы файлами: править на месте, не `sed -i`.
6. `docker compose up -d livekit`, выкатка API кнопкой, `docker compose up -d nginx`.
7. Владелец: `set-operator-role <id> owner` (`docs/operations.md`).
8. TURN по TLS уже в `deploy/livekit/livekit.yaml` и `deploy/compose.yaml`: до
   выпуска сертификата `rtc` LiveKit с ними не запустится — сначала п. 5.

## Выкатка

Actions → Deploy → Run workflow, поле пустое — последний коммит `master`. Нужен
прошедший CI на этом коммите и собранный образ: сразу после слияния подождать, пока
закончатся оба workflow.

Изменения в `deploy/` выкатка не переносит: скрипты, cron, `compose.yaml` и конфиги
nginx копируются на сервер руками, как при первой установке.

## Откат

```
cd /opt/base-of-wellness
ls bow/ui/releases/                    # хэши, статика которых ещё на диске
```

Выкатить прежний коммит кнопкой с его хэшем. Если миграция нового коммита несовместима
со старым кодом — восстановить дамп из `bow/backups/` (`pg_restore --clean`) до
выкатки.
