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
    release.env             BOW_TAG=<хэш коммита> — пишет bow-deploy
    api.env                 BOW_* для API
    postgres.env            POSTGRES_PASSWORD
    nginx/                  deploy/nginx/*.conf
    ui/releases/<хэш>/app/  статика интерфейса, ui/current — ссылка на выкаченную
    backups/                дампы БД перед каждой выкаткой, последние 10
/usr/local/sbin/bow-deploy      deploy/bow-deploy, root:root 755
/usr/local/bin/bow-deploy-ssh   deploy/bow-deploy-ssh, root:root 755
/etc/sudoers.d/bow-deploy       deploy ALL=(root) NOPASSWD: /usr/local/sbin/bow-deploy
/etc/cron.d/bow                 deploy/cron/bow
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
   BOW_OPERATOR_TOKENS=<токен>:<operator_id>
   ```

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
6. GitHub, Settings → Secrets and variables → Actions:
   - секрет `DEPLOY_SSH_KEY` — закрытый ключ к строке из п. 5;
   - секрет `DEPLOY_KNOWN_HOSTS` — `ssh-keyscan 203.0.113.10`, сверенный с
     `/etc/ssh/ssh_host_ed25519_key.pub` на сервере;
   - переменная `DEPLOY_HOST` — `203.0.113.10`.
7. Actions → Deploy → Run workflow. Затем `docker compose up -d nginx`: nginx
   пересоздаётся с новыми томами и сетью.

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
