# Deploy заавар — Cosplay X-Mas (`https://tsahirmaa-haru.com/xmas2026`)

Docker дээр бүх зүйл ажиллана:

| Үйлчилгээ | Үүрэг |
|---|---|
| `nginx` | 80/443 порт, HTTPS, `/xmas2026/api` → backend, `/xmas2026` → frontend, static файл |
| `certbot` | Let's Encrypt-ийн **үнэгүй** SSL сертификат, 12 цаг тутам автоматаар шинэчилнэ |
| `frontend` | Next.js (standalone) |
| `optcg` | One Piece TCG тэмцээний тусдаа сайт (`/optcg`, Next.js standalone) |
| `backend` | Django + gunicorn (асахдаа migration, collectstatic автоматаар) |
| `scheduler` | Арын worker (`run_worker`): OTP имэйл/SMS-ийн дараалал, тасалбарын QR имэйл, төлөх хугацаа дууссан захиалгыг 15 минут тутам цуцлах |

**PostgreSQL нь Docker-т биш, серверийн өөр дээр суусан** (2б алхам). Контейнер дотроос `localhost` нь
контейнер өөрөө тул backend серверийн PostgreSQL руу `host.docker.internal`-аар холбогдоно.

Бусад өгөгдөл Docker volume-д: `media` (ая, зохиолын файл), `static`.

---

## 1. Серверийн бэлтгэл

**Шаардлага:** Ubuntu 22.04/24.04 (эсвэл Docker ажилладаг Linux), 2GB+ RAM, 20GB+ диск.

1. **DNS:** `tsahirmaa-haru.com`-ийн **A бичлэгийг** серверийн IP хаяг руу заана. Тархахыг хүлээнэ:
   ```bash
   dig +short tsahirmaa-haru.com   # серверийн IP гарах ёстой
   ```
2. **Firewall:** 80, 443 портыг нээнэ.
   ```bash
   sudo ufw allow 22,80,443/tcp && sudo ufw enable
   ```
3. **Docker суулгах:**
   ```bash
   curl -fsSL https://get.docker.com | sudo sh
   sudo usermod -aG docker $USER   # дараа нь дахин нэвтэрнэ
   docker compose version          # v2 байх ёстой
   ```

## 2. Код хуулах

```bash
sudo mkdir -p /opt/xmas2026 && sudo chown $USER /opt/xmas2026
# git ашиглавал:
git clone <repo-url> /opt/xmas2026
# эсвэл өөрийн компьютерээс:
rsync -av --exclude node_modules --exclude .next --exclude .venv --exclude '.env' \
  --exclude 'backend/media' --exclude backups ./ user@SERVER:/opt/xmas2026/
cd /opt/xmas2026
```

## 2б. PostgreSQL бэлдэх (серверийн)

1. Суулгах (байхгүй бол): `sudo apt install -y postgresql`
2. Хэрэглэгч, DB үүсгэх (нууц үгийг `deploy/.env`-ийн `POSTGRES_PASSWORD`-тэй ижил болгоно):
   ```bash
   sudo -u postgres psql -c "CREATE ROLE xmas2026 LOGIN PASSWORD 'НУУЦ_ҮГ';"
   sudo -u postgres psql -c "CREATE DATABASE xmas2026 OWNER xmas2026;"
   ```
3. Docker контейнерээс холбогдох эрх. Тохиргооны замыг олох:
   ```bash
   sudo -u postgres psql -tAc "SHOW config_file; SHOW hba_file;"
   ```
   - `postgresql.conf`: `listen_addresses = '*'` (анхдагч нь зөвхөн `localhost` — контейнер хүрэхгүй)
   - `pg_hba.conf`-ийн төгсгөлд (зөвхөн Docker-ийн сүлжээнээс):
     ```
     host  xmas2026  xmas2026  172.16.0.0/12  scram-sha-256
     ```
   ```bash
   sudo systemctl restart postgresql
   sudo ufw allow from 172.16.0.0/12 to any port 5432 proto tcp   # ufw идэвхтэй бол
   ```
   > 5432 портыг гаднаас **бүү** нээ — `ufw` зөвхөн 22/80/443-ийг нээлттэй байлгана.

## 3. Тохиргоо (`deploy/.env`)

```bash
./deploy/scripts/setup-env.sh
nano deploy/.env
```

`setup-env.sh` нь `SECRET_KEY`, DB нууц үг (`POSTGRES_PASSWORD` — 2б-д үүсгэсэн хэрэглэгчийнхтэй ижил байх ёстой), **`TICKET_QR_KEY`** (тасалбарын QR шифрлэх түлхүүр)-ийг автоматаар үүсгэнэ.
Дараахыг өөрөө бөглөнө:

| Хувьсагч | Утга |
|---|---|
| `DOMAIN` | `tsahirmaa-haru.com` |
| `LETSENCRYPT_EMAIL` | Сертификатын мэдэгдэл очих имэйл |
| `PAYMENT_ACCOUNT_HOLDER` | Дансны эзэмшигчийн нэр (сайтад харагдана) |
| `EMAIL_HOST_USER` / `EMAIL_HOST_PASSWORD` | Gmail хаяг / Google **App password** |
| `SENTRY_DSN` | (Сонголттой) Алдааны мониторинг — §8б-г харна уу |

> ⚠️ `TICKET_QR_KEY`-ийг тасалбар зарж эхэлсний дараа **бүү солиорой** — солибол өмнө илгээсэн бүх QR хүчингүй болно.
> `deploy/.env`-ийн нөөцийг аюулгүй газар хадгална уу.

## 4. SSL сертификат авч, анх асаах

```bash
./deploy/scripts/init-letsencrypt.sh
```

Script:
1. OpenSSL-ээр түр (self-signed) сертификат үүсгэж nginx-ийг асаана (бүх image-ийг build хийнэ — хэдэн минут),
2. Let's Encrypt-ээс жинхэнэ сертификат авна (webroot шалгалт, 80 порт),
3. nginx-ийг reload хийнэ.

> Анх туршихдаа `deploy/.env`-д `LETSENCRYPT_STAGING=1` тавьж ажиллуулбал Let's Encrypt-ийн хязгаарт
> (долоо хоногт 5 удаа) орохгүй. Ажилласны дараа `0` болгоод дахин ажиллуулна.

## 4б. Серверт nginx аль хэдийн байвал (`NGINX_MODE=behind-proxy`)

`init-letsencrypt.sh` ажиллуулахад **«failed to bind host port 0.0.0.0:80 … address already in use»** гарвал серверт
өөр веб сервер (ихэвчлэн nginx) 80 портыг эзэлсэн байна. Шалгах:

```bash
sudo ss -ltnp 'sport = :80'                       # аль програм
ls /etc/nginx/sites-enabled/                      # host nginx-д ямар сайтууд байгааг
sudo nginx -T 2>/dev/null | grep -E "server_name|listen"
```

- **Host nginx хэрэггүй** (зөвхөн default хуудас) бол зогсоогоод 4-р алхмыг дахин ажиллуулна:
  `sudo systemctl disable --now nginx`
- **Host nginx өөр сайт ажиллуулж байгаа** бол түүнийг үлдээгээд бидний stack-ийг ард нь ажиллуулна:

1. `deploy/.env`-д:
   ```
   NGINX_MODE=behind-proxy
   NGINX_HTTP_BIND=127.0.0.1:8080
   NGINX_HTTPS_BIND=127.0.0.1:8443
   ```
2. Stack-ийг асаана (`init-letsencrypt.sh` хэрэггүй):
   ```bash
   docker compose --env-file deploy/.env up -d --build
   curl -I http://127.0.0.1:8080/xmas2026/      # 200 гарах ёстой
   ```
3. Host nginx-д `/xmas2026`, `/optcg`-ийг дамжуулах тохиргоо нэмнэ:
   ```bash
   sudo cp deploy/nginx/host/xmas2026-locations.conf /etc/nginx/snippets/
   ```
   - `tsahirmaa-haru.com`-ийн server блок **байгаа** бол түүн дотор (HTTPS блокт) `include snippets/xmas2026-locations.conf;` нэмнэ.
   - **Байхгүй** бол бэлэн файлыг ашиглана:
     ```bash
     sudo cp deploy/nginx/host/tsahirmaa-haru.com.conf /etc/nginx/sites-available/tsahirmaa-haru.com
     sudo ln -s /etc/nginx/sites-available/tsahirmaa-haru.com /etc/nginx/sites-enabled/
     ```
   ```bash
   sudo nginx -t && sudo systemctl reload nginx
   ```
4. HTTPS (Let's Encrypt) — host nginx дээр:
   ```bash
   sudo apt install -y certbot python3-certbot-nginx
   sudo certbot --nginx -d tsahirmaa-haru.com     # 443 блок нэмж, автоматаар шинэчилнэ
   ```

## 5. Админ хэрэглэгч үүсгэх

```bash
docker compose --env-file deploy/.env exec backend python manage.py createsuperuser
```

Дараа нь:
- Сайт: https://tsahirmaa-haru.com/xmas2026/
- Удирдлага: https://tsahirmaa-haru.com/xmas2026/admin (админ хэрэглэгчээр нэвтэрнэ)
- One Piece TCG: https://tsahirmaa-haru.com/optcg (зохион байгуулагч: `/optcg/admin` — бүртгэл анхнаасаа хаалттай, эндээс нээнэ)
- Нөөц Django admin: https://tsahirmaa-haru.com/xmas2026/django-admin/

Имэйл тохиргоог шалгах:
```bash
docker compose --env-file deploy/.env exec backend python manage.py send_test_email өөрийн_хаяг@gmail.com
```

**Үүдний ажилтан (QR уншигч апп):** ердийн бүртгэлээр бүртгүүлсэн хэрэглэгчид Django admin → Хэрэглэгчид →
«Үүдний ажилтан» (`is_gate_staff`)-ийг чагтална. Тэр зөвхөн `POST /xmas2026/api/tickets/scan/`-д хандана,
бусад админ API (`/api/admin/...`) 403 буцаана. Үүдэнд ажиллах хүнд `is_staff` бүү өгөөрэй.

## 6. Шинэчлэл гаргах

Код өөрчлөгдсөн бол:
```bash
cd /opt/xmas2026
./deploy/scripts/deploy.sh      # git pull (байвал) → build → up -d → nginx reload
```
Migration болон static файл backend асахдаа автоматаар хийгдэнэ.

`/optcg` анх гаргахад `behind-proxy` горимд host nginx-ийн тохиргоог дахин хуулна:
```bash
sudo cp deploy/nginx/host/xmas2026-locations.conf /etc/nginx/snippets/
sudo nginx -t && sudo systemctl reload nginx
```

## 7. Нөөц (backup)

```bash
./deploy/scripts/backup.sh       # backups/YYYYmmdd-HHMMSS/{db.sql.gz, media.tar.gz}
```
Өдөр бүр автоматаар (crontab -e):
```
0 3 * * * cd /opt/xmas2026 && ./deploy/scripts/backup.sh >> backups/backup.log 2>&1
```
14 хоногоос хуучин нөөц автоматаар устна. `backups/`-ийг өөр сервер/диск рүү хуулж байх нь зүйтэй.

`backup.sh` серверийн `pg_dump`-ийг ашиглана (`postgresql-client` суусан байх).

**Сэргээх:**
```bash
gunzip -c backups/<огноо>/db.sql.gz | PGPASSWORD='НУУЦ_ҮГ' psql -h localhost -U xmas2026 -d xmas2026
docker compose --env-file deploy/.env exec -T backend tar -xzf - -C /app < backups/<огноо>/media.tar.gz
```

## 8. Өдөр тутмын командууд

```bash
C="docker compose --env-file deploy/.env"
$C ps                         # төлөв
$C logs -f backend            # backend log (nginx, frontend, scheduler, certbot ч мөн адил)
$C restart backend            # дахин асаах
$C exec backend python manage.py shell
$C down                       # зогсоох (өгөгдөл volume-д үлдэнэ)
$C logs -f scheduler          # OTP, тасалбарын имэйлийн worker
```

## 8б. Мониторинг

**Uptime / төлөв:** `https://tsahirmaa-haru.com/xmas2026/api/health/` — бүх зүйл хэвийн бол `200`, үгүй бол `503`.
Нийтэд зөвхөн `{"status": "ok"}` харагдана. Дэлгэрэнгүйг `.env`-ийн `HEALTH_TOKEN`-оор харна
(`/xmas2026/api/health/?token=<HEALTH_TOKEN>` эсвэл `X-Health-Token` толгой):

```json
{"status": "ok", "checks": {"database": true, "worker": true, "otp_queue": true, "ticket_emails": true}}
```

| Шалгалт | `false` бол |
|---|---|
| `database` | PostgreSQL-д холбогдохгүй байна |
| `worker` | `scheduler` контейнер 2 минутаас удаан чимээгүй — `$C logs scheduler`, `$C restart scheduler` |
| `otp_queue` | OTP 1 минутаас удаан дараалалд хүлээгдэж байна (worker зогссон эсвэл SMTP/SMS удааширсан) |
| `ticket_emails` | Тасалбарын имэйл 15 минутад очоогүй, эсвэл 6 оролдлого бүтэлгүйтсэн — SMTP-г шалгаад админаас «дахин илгээх» |

UptimeRobot, Better Stack (үнэгүй) зэрэгт энэ URL-ийг 1-5 минут тутам шалгуулж, `200` биш бол имэйл/Telegram-аар мэдэгдүүлнэ.

**Алдаа (Sentry):** https://sentry.io дээр Django төсөл үүсгээд DSN-ийг `deploy/.env`-д `SENTRY_DSN=`-д тавиад
`./deploy/scripts/deploy.sh`. 500 алдаа, worker-ийн алдаа, OTP/тасалбарын имэйл эцэслэн бүтэлгүйтсэн тохиолдол очно.
Нууц үг, OTP код, хүсэлтийн бие, IP Sentry-д илгээгдэхгүй (`config/settings.py`).

## 8в. Claude холбох (MCP)

Супер админ өөрийн Claude-аас захиалга, бүртгэл, төлбөр, сайтын агуулгыг харж, өөрчилж болно.
Хаяг: `https://tsahirmaa-haru.com/xmas2026/api/mcp`

- **claude.ai / апп:** Settings → Connectors → Add custom connector → дээрх хаяг → Connect.
- **Claude Code:** `claude mcp add --transport http tsakhirmaa https://tsahirmaa-haru.com/xmas2026/api/mcp`, дараа нь `/mcp` → Authenticate.

Нээгдэх хуудсанд супер админы имэйл/утас, нууц үгээ оруулна. `behind-proxy` горимд эхлээд host nginx-ийн snippet-ийг
шинэчилнэ (§6-ийн `sudo cp ...`).

- **Салгах:** Django admin → «Claude холболтууд» → мөрийг устгана. Нууц үгээ солиход ч бүх холболт салдаг.
- **Түүх:** Django admin → «Claude-ийн үйлдлүүд» — өөрчлөлт бүр (хэн, юуг, ямар утгаар, үр дүн). Уншсаныг тэмдэглэхгүй.
- Банкны хуулга (.xlsx) импортлохыг админ хуудаснаас хийнэ, MCP-д байхгүй.

## 9. Асуудал гарвал

| Шинж тэмдэг | Шалгах |
|---|---|
| Сертификат авч чадахгүй | DNS серверийн IP руу заасан эсэх, 80 порт нээлттэй эсэх, `$C logs certbot` |
| 502 Bad Gateway | `$C ps` — backend/frontend асаагүй байж магадгүй; `$C logs backend` |
| Файл байршуулахад 413 | nginx `client_max_body_size` (200m) |
| Имэйл / OTP явахгүй | `/api/health/`, `$C logs scheduler` (worker асаалттай эсэх), `send_test_email`, App password |
| Тасалбарын QR хүчингүй | `TICKET_QR_KEY` солигдсон эсэх |
| DB-д холбогдохгүй (`connection refused` / `timeout`) | `listen_addresses`, `pg_hba.conf`-ийн `172.16.0.0/12` мөр, `ufw` 5432 дүрэм; `POSTGRES_PASSWORD` таарч байгаа эсэх |

## Тэмдэглэл

- Local-ийн өгөгдөл (туршилтын захиалга г.м.) production руу шилжихгүй. Арга хэмжээ, тэмцээний удирдамж,
  FAQ зэрэг анхны өгөгдөл migration-оор автоматаар үүснэ.
- Ая, зохиолын файлууд (`media`) нийтэд нээлттэй биш — зөвхөн эзэмшигч болон админ API-аар татна.
- Хуучин `db` контейнерээс шилжих: доорх «Docker DB → серверийн PostgreSQL» хэсгийг харна уу.
- Домэйны үндэс (`https://tsahirmaa-haru.com/`) нь өдөрлөг, One Piece TCG хоёрыг сонгох хуудас
  (`frontend/src/app/portal`, local-д `/xmas2026/portal`). nginx `location = /`-ийг тэнд дамжуулна:
  standalone — `deploy/nginx/standalone/xmas2026.conf.template`, behind-proxy — `deploy/nginx/host/xmas2026-locations.conf`
  (host-ын `tsahirmaa-haru.com.conf`-д `location = /` давхар байвал устгана).

## Docker DB → серверийн PostgreSQL (нэг удаа)

Өмнө нь `db` контейнер ашиглаж байсан бол (**шинэ кодыг `git pull` хийхээс өмнө**):
```bash
cd /opt/xmas2026
docker compose --env-file deploy/.env exec -T db pg_dump -U xmas2026 -d xmas2026 --no-owner > ~/xmas2026-docker.sql
docker compose --env-file deploy/.env down
git pull
```
2б алхмаар серверийн PostgreSQL-ийг бэлдээд:
```bash
PGPASSWORD='НУУЦ_ҮГ' psql -h localhost -U xmas2026 -d xmas2026 < ~/xmas2026-docker.sql
docker compose --env-file deploy/.env up -d --build --remove-orphans
docker volume rm xmas2026_pgdata      # бүгд зөв ажиллаж байгааг шалгасны дараа
```
