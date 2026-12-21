#!/usr/bin/env bash
# deploy/.env-ийг deploy/.env.example-ээс үүсгэж, нууц утгуудыг (SECRET_KEY, DB нууц үг, QR түлхүүр) санамсаргүйгээр бөглөнө.
# Хэрэглээ: ./deploy/scripts/setup-env.sh          → production (deploy/.env.example)
#           ./deploy/scripts/setup-env.sh test     → тест орчин (deploy/.env.test.example, DEPLOY.md → «Тест орчин»)
set -euo pipefail

cd "$(dirname "$0")/../.."
case "${1:-}" in
  "")   EXAMPLE=deploy/.env.example ;;
  test) EXAMPLE=deploy/.env.test.example ;;
  *)    echo "Хэрэглээ: $0 [test]"; exit 1 ;;
esac
TARGET=deploy/.env

if [[ -f "$TARGET" ]]; then
  echo "⚠  $TARGET аль хэдийн байна — дарж бичихгүй. (QR түлхүүрийг солибол өмнөх тасалбарууд хүчингүй болно.)"
  exit 1
fi

command -v openssl >/dev/null || { echo "openssl суулгана уу."; exit 1; }

secret_key=$(openssl rand -base64 48 | tr -d '\n/+=' | cut -c1-60)
db_password=$(openssl rand -hex 24)
# Fernet түлхүүр: 32 byte, URL-safe base64
qr_key=$(openssl rand -base64 32 | tr '+/' '-_' | tr -d '\n')

sed \
  -e "s|^SECRET_KEY=__GENERATE__|SECRET_KEY=${secret_key}|" \
  -e "s|^POSTGRES_PASSWORD=__GENERATE__|POSTGRES_PASSWORD=${db_password}|" \
  -e "s|^TICKET_QR_KEY=__GENERATE__|TICKET_QR_KEY=${qr_key}|" \
  "$EXAMPLE" > "$TARGET"
chmod 600 "$TARGET"

echo "✓ $TARGET үүслээ. Дараах утгуудыг шалгаж бөглөнө үү:"
echo "   DOMAIN, LETSENCRYPT_EMAIL, PAYMENT_ACCOUNT_HOLDER, EMAIL_HOST_USER, EMAIL_HOST_PASSWORD, DEFAULT_FROM_EMAIL"
