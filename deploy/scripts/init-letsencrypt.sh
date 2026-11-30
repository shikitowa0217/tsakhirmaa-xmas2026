#!/usr/bin/env bash
# Анхны SSL сертификат авах (Let's Encrypt, үнэгүй).
#  1) nginx асахын тулд OpenSSL-ээр түр (self-signed) сертификат үүсгэнэ
#  2) nginx-ийг асаана
#  3) Түр сертификатыг устгаж, certbot-оор жинхэнэ сертификат авна (webroot)
#  4) nginx-ийг reload хийнэ
# Дараа нь certbot контейнер 12 цаг тутам автоматаар шинэчилнэ.
#
# Хэрэглээ: ./deploy/scripts/init-letsencrypt.sh
# Урьдчилсан нөхцөл: DOMAIN-ийн A бичлэг энэ серверийн IP руу заасан, 80/443 порт нээлттэй.
set -euo pipefail

cd "$(dirname "$0")/../.."
ENV_FILE=deploy/.env
[[ -f "$ENV_FILE" ]] || { echo "$ENV_FILE алга. Эхлээд ./deploy/scripts/setup-env.sh ажиллуулна уу."; exit 1; }

# shellcheck source=lib.sh
source deploy/scripts/lib.sh
load_env "$ENV_FILE"
: "${DOMAIN:?DOMAIN тохируулна уу}"
: "${LETSENCRYPT_EMAIL:?LETSENCRYPT_EMAIL тохируулна уу}"
STAGING="${LETSENCRYPT_STAGING:-0}"

if [[ "${NGINX_MODE:-standalone}" != "standalone" ]]; then
  echo "NGINX_MODE=${NGINX_MODE} — SSL-ийг серверийн (host) nginx хариуцна. Энэ script хэрэггүй."
  echo "Асаах: docker compose --env-file deploy/.env up -d --build   (дэлгэрэнгүй: DEPLOY.md → «Серверт nginx аль хэдийн байвал»)"
  exit 0
fi

COMPOSE=(docker compose --env-file "$ENV_FILE")
CERT_DIR="deploy/certbot/conf/live/${DOMAIN}"

mkdir -p deploy/certbot/conf deploy/certbot/www

if [[ -f "${CERT_DIR}/fullchain.pem" ]] && ! grep -q "self-signed" "${CERT_DIR}/.dummy" 2>/dev/null; then
  read -r -p "${DOMAIN}-ийн сертификат аль хэдийн байна. Дахин авах уу? [y/N] " answer
  [[ "$answer" =~ ^[Yy]$ ]] || exit 0
fi

echo "### 1/4 Түр (self-signed) сертификат үүсгэж байна (OpenSSL)..."
mkdir -p "$CERT_DIR"
openssl req -x509 -nodes -newkey rsa:2048 -days 1 \
  -keyout "${CERT_DIR}/privkey.pem" \
  -out "${CERT_DIR}/fullchain.pem" \
  -subj "/CN=${DOMAIN}" 2>/dev/null
echo "self-signed" > "${CERT_DIR}/.dummy"

echo "### 2/4 Үйлчилгээнүүдийг асааж байна (build хийж магадгүй)..."
"${COMPOSE[@]}" up -d --build nginx

echo "### 3/4 Түр сертификатыг устгаж, Let's Encrypt-ээс жинхэнэ сертификат авч байна..."
"${COMPOSE[@]}" run --rm --entrypoint sh certbot -c \
  "rm -rf /etc/letsencrypt/live/${DOMAIN} /etc/letsencrypt/archive/${DOMAIN} /etc/letsencrypt/renewal/${DOMAIN}.conf"

staging_arg=""
[[ "$STAGING" == "1" ]] && staging_arg="--staging"

"${COMPOSE[@]}" run --rm --entrypoint certbot certbot certonly \
  --webroot -w /var/www/certbot \
  $staging_arg \
  -d "$DOMAIN" -d "www.$DOMAIN" \
  --email "$LETSENCRYPT_EMAIL" \
  --rsa-key-size 4096 \
  --agree-tos --no-eff-email --non-interactive

echo "### 4/4 nginx reload..."
"${COMPOSE[@]}" exec nginx nginx -s reload

echo "✓ Сертификат бэлэн: https://${DOMAIN}/xmas2026/"
[[ "$STAGING" == "1" ]] && echo "  (Staging сертификат — browser итгэхгүй. LETSENCRYPT_STAGING=0 болгоод дахин ажиллуулна уу.)"
