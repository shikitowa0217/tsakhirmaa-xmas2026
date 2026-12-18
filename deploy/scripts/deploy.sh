#!/usr/bin/env bash
# Шинэ хувилбарыг build хийж асаана (migration, collectstatic автоматаар).
# Хэрэглээ: ./deploy/scripts/deploy.sh
set -euo pipefail

cd "$(dirname "$0")/../.."
ENV_FILE=deploy/.env
[[ -f "$ENV_FILE" ]] || { echo "$ENV_FILE алга. Эхлээд ./deploy/scripts/setup-env.sh ажиллуулна уу."; exit 1; }

# shellcheck source=lib.sh
source deploy/scripts/lib.sh
load_env "$ENV_FILE"
COMPOSE=(docker compose --env-file "$ENV_FILE")

if [[ "${NGINX_MODE:-standalone}" == "standalone" && ! -f "deploy/certbot/conf/live/${DOMAIN}/fullchain.pem" ]]; then
  echo "SSL сертификат алга. Эхлээд ./deploy/scripts/init-letsencrypt.sh ажиллуулна уу."
  exit 1
fi

if [[ -d .git ]]; then
  echo "### Шинэ код татаж байна..."
  git pull --ff-only
fi

echo "### Build..."
"${COMPOSE[@]}" build

echo "### Асааж байна..."
"${COMPOSE[@]}" up -d --remove-orphans

echo "### nginx тохиргоо шалгах, reload..."
"${COMPOSE[@]}" exec nginx nginx -t
"${COMPOSE[@]}" exec nginx nginx -s reload

# Build үед backend-д хандах боломжгүй тул prerender хийгдсэн хуудас нөөц (FALLBACK_EVENT) утгатай байдаг.
# Асмагц cache-ийг цэвэрлэж, эхний зочноос л жинхэнэ мэдээлэл харагдуулна.
echo "### Сайтын cache цэвэрлэж байна..."
for _ in {1..15}; do
  if "${COMPOSE[@]}" exec -T frontend node -e '
    fetch("http://127.0.0.1:3000/xmas2026/internal/revalidate", {
      method: "POST",
      headers: { "X-Revalidate-Secret": process.env.REVALIDATE_SECRET || "" },
    }).then((r) => process.exit(r.ok ? 0 : 1), () => process.exit(1));
  ' 2>/dev/null; then
    echo "  ✓"; break
  fi
  sleep 2
done

echo "### Төлөв:"
"${COMPOSE[@]}" ps

echo
echo "✓ https://${DOMAIN}/xmas2026/"
echo "✓ https://${DOMAIN}/optcg"
echo "  Админ эрхтэй хэрэглэгч үүсгэх: docker compose --env-file deploy/.env exec backend python manage.py createsuperuser"
