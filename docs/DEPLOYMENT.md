# Deployment Guide

This guide describes a production deployment of the backend service on Ubuntu Server with PostgreSQL, Redis, Gunicorn, Nginx, Celery, Celery Beat, systemd, and Let's Encrypt.

The repository does not currently include committed deployment unit files or Nginx configuration files. The examples below are templates based on the backend entrypoints.

## Runtime Assumptions

- Project path: `/srv/wis2/app`
- Application user: `wis2`
- Django settings: `config.settings.prod`
- WSGI application: `config.wsgi:application`
- Celery app: `config.celery_app`
- Static root: `/srv/wis2/app/staticfiles`
- Gunicorn socket: `/run/wis2/gunicorn.sock`
- Domain: `example.com`

Adjust these values for your server.

## Install System Packages

```bash
sudo apt update
sudo apt upgrade
sudo apt install python3.11 python3.11-venv python3-pip git nginx postgresql postgresql-contrib redis-server certbot python3-certbot-nginx
```

Create the application user and directories:

```bash
sudo adduser --system --group --home /srv/wis2 wis2
sudo mkdir -p /srv/wis2/app
sudo chown -R wis2:wis2 /srv/wis2
```

## Deploy Code

```bash
sudo -u wis2 git clone <repository-url> /srv/wis2/app
cd /srv/wis2/app
```

If deploying from a local archive, copy it into `/srv/wis2/app` and fix ownership:

```bash
sudo chown -R wis2:wis2 /srv/wis2/app
```

## PostgreSQL

```bash
sudo -u postgres psql
```

```sql
CREATE DATABASE wis2;
CREATE USER wis2 WITH PASSWORD 'replace-with-a-strong-password';
ALTER ROLE wis2 SET client_encoding TO 'utf8';
ALTER ROLE wis2 SET default_transaction_isolation TO 'read committed';
ALTER ROLE wis2 SET timezone TO 'Europe/Berlin';
GRANT ALL PRIVILEGES ON DATABASE wis2 TO wis2;
\c wis2
CREATE EXTENSION IF NOT EXISTS pg_trgm;
\q
```

The project uses a PostgreSQL ICU collation named `ci_und`. Use a PostgreSQL build with ICU support.

## Python Environment

```bash
cd /srv/wis2/app
sudo -u wis2 python3.11 -m venv venv
sudo -u wis2 ./venv/bin/pip install --upgrade pip
sudo -u wis2 ./venv/bin/pip install -r requirements.txt
```

## Environment Variables

Create `/srv/wis2/app/.env`:

```bash
sudo -u wis2 nano /srv/wis2/app/.env
```

Example:

```env
DEBUG=False
SECRET_KEY=replace-with-a-long-random-secret
ALLOWED_HOSTS=example.com,www.example.com,127.0.0.1,localhost
DATABASE_URL=postgres://wis2:replace-with-a-strong-password@127.0.0.1:5432/wis2
```

Secure it:

```bash
sudo chmod 600 /srv/wis2/app/.env
sudo chown wis2:wis2 /srv/wis2/app/.env
```

## Django Setup

```bash
cd /srv/wis2/app
sudo -u wis2 ./venv/bin/python manage.py migrate --settings=config.settings.prod
sudo -u wis2 ./venv/bin/python manage.py collectstatic --noinput --settings=config.settings.prod
sudo -u wis2 ./venv/bin/python manage.py createsuperuser --settings=config.settings.prod
```

Verify OpenAPI generation:

```bash
sudo -u wis2 ./venv/bin/python manage.py spectacular --file /tmp/wis2-openapi.yaml --validate --settings=config.settings.prod
```

## Redis

```bash
sudo systemctl enable --now redis-server
redis-cli ping
```

Expected response:

```text
PONG
```

## Gunicorn systemd Service

Create `/etc/systemd/system/wis2-gunicorn.service`:

```ini
[Unit]
Description=WIS2 Gunicorn service
After=network.target postgresql.service

[Service]
User=wis2
Group=www-data
WorkingDirectory=/srv/wis2/app
Environment=DJANGO_SETTINGS_MODULE=config.settings.prod
RuntimeDirectory=wis2
RuntimeDirectoryMode=0755
ExecStart=/srv/wis2/app/venv/bin/gunicorn config.wsgi:application \
  --workers 3 \
  --bind unix:/run/wis2/gunicorn.sock \
  --access-logfile - \
  --error-logfile -
Restart=always

[Install]
WantedBy=multi-user.target
```

Enable and start it:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now wis2-gunicorn
sudo systemctl status wis2-gunicorn
```

## Celery Worker systemd Service

Create `/etc/systemd/system/wis2-celery.service`:

```ini
[Unit]
Description=WIS2 Celery worker
After=network.target redis-server.service postgresql.service

[Service]
Type=simple
User=wis2
Group=wis2
WorkingDirectory=/srv/wis2/app
Environment=DJANGO_SETTINGS_MODULE=config.settings.prod
ExecStart=/srv/wis2/app/venv/bin/celery -A config.celery_app worker -l info
Restart=always

[Install]
WantedBy=multi-user.target
```

Enable and start it:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now wis2-celery
sudo systemctl status wis2-celery
```

## Celery Beat systemd Service

Create `/etc/systemd/system/wis2-celerybeat.service`:

```ini
[Unit]
Description=WIS2 Celery Beat scheduler
After=network.target redis-server.service postgresql.service

[Service]
Type=simple
User=wis2
Group=wis2
WorkingDirectory=/srv/wis2/app
Environment=DJANGO_SETTINGS_MODULE=config.settings.prod
ExecStart=/srv/wis2/app/venv/bin/celery -A config.celery_app beat -l info
Restart=always

[Install]
WantedBy=multi-user.target
```

Enable and start it:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now wis2-celerybeat
sudo systemctl status wis2-celerybeat
```

Configure periodic tasks in Django admin with task name:

```text
apps.wis.tasks.import_pegelonline_task
```

## Nginx Reverse Proxy

Create `/etc/nginx/sites-available/wis2`:

```nginx
server {
    listen 80;
    server_name example.com www.example.com;

    client_max_body_size 20m;

    location /static/ {
        alias /srv/wis2/app/staticfiles/;
        expires 30d;
        add_header Cache-Control "public";
    }

    location / {
        proxy_pass http://unix:/run/wis2/gunicorn.sock;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_redirect off;
    }
}
```

Enable it:

```bash
sudo ln -s /etc/nginx/sites-available/wis2 /etc/nginx/sites-enabled/wis2
sudo nginx -t
sudo systemctl reload nginx
```

## SSL with Let's Encrypt

```bash
sudo certbot --nginx -d example.com -d www.example.com
sudo certbot renew --dry-run
```

Check the renewal timer:

```bash
systemctl list-timers | grep certbot
```

## Data Import Directories

```bash
sudo mkdir -p /srv/wis2/imports/bsh /srv/wis2/imports/dmi /srv/wis2/imports/nl
sudo chown -R wis2:wis2 /srv/wis2/imports
```

Manual imports:

```bash
cd /srv/wis2/app
sudo -u wis2 ./venv/bin/python manage.py import_pegelonline --settings=config.settings.prod
sudo -u wis2 ./venv/bin/python manage.py import_bsh --path /srv/wis2/imports/bsh --settings=config.settings.prod
sudo -u wis2 ./venv/bin/python manage.py import_dk --path /srv/wis2/imports/dmi --settings=config.settings.prod
sudo -u wis2 ./venv/bin/python manage.py import_nl --path /srv/wis2/imports/nl --commit --settings=config.settings.prod
```

## Verification

Check services:

```bash
sudo systemctl status wis2-gunicorn
sudo systemctl status wis2-celery
sudo systemctl status wis2-celerybeat
sudo systemctl status nginx
sudo systemctl status redis-server
sudo systemctl status postgresql
```

Check HTTP routes:

```bash
curl https://example.com/api/schema/
curl https://example.com/api/docs/
curl https://example.com/api/v2/gauges/
```

Check logs:

```bash
sudo journalctl -u wis2-gunicorn -f
sudo journalctl -u wis2-celery -f
sudo journalctl -u wis2-celerybeat -f
sudo tail -f /var/log/nginx/error.log
```

## Updates

```bash
cd /srv/wis2/app
sudo -u wis2 git pull
sudo -u wis2 ./venv/bin/pip install -r requirements.txt
sudo -u wis2 ./venv/bin/python manage.py migrate --settings=config.settings.prod
sudo -u wis2 ./venv/bin/python manage.py collectstatic --noinput --settings=config.settings.prod
sudo systemctl restart wis2-gunicorn wis2-celery wis2-celerybeat
```

## Troubleshooting

### Gunicorn cannot import Django settings

Confirm:

- `/srv/wis2/app/.env` exists.
- Dependencies are installed in `/srv/wis2/app/venv`.
- The service uses `WorkingDirectory=/srv/wis2/app`.
- The service sets `DJANGO_SETTINGS_MODULE=config.settings.prod`.

### Nginx returns 502

Check the Gunicorn socket and logs:

```bash
ls -l /run/wis2/gunicorn.sock
sudo journalctl -u wis2-gunicorn -n 100
```

### Static files return 404

Run:

```bash
sudo -u wis2 ./venv/bin/python manage.py collectstatic --noinput --settings=config.settings.prod
```

Then confirm:

```bash
ls -la /srv/wis2/app/staticfiles
```

### Migrations fail on `ci_und`

Use PostgreSQL with ICU collation support.

### Migrations fail on `pg_trgm`

Install contrib packages and create the extension:

```bash
sudo apt install postgresql-contrib
sudo -u postgres psql -d wis2 -c "CREATE EXTENSION IF NOT EXISTS pg_trgm;"
```

### Celery tasks do not run

Check:

```bash
redis-cli ping
sudo systemctl status wis2-celery
sudo systemctl status wis2-celerybeat
```

Confirm the periodic task exists in Django admin and uses:

```text
apps.wis.tasks.import_pegelonline_task
```
