#!/usr/bin/env bash
# Script-үүдийн нийтлэг функц.

# deploy/.env-ийг мөр мөрөөр нь уншиж export хийнэ.
# `source` ашиглахгүй — "Худалдаа хөгжлийн банк" шиг зайтай, хашилтгүй утгыг bash команд гэж андуурдаг.
# (Docker compose env_file нь ийм утгыг зөв уншдаг тул файлд хашилт нэмэх шаардлагагүй.)
load_env() {
  local file="$1" key value
  while IFS= read -r line || [[ -n "$line" ]]; do
    line="${line%$'\r'}"
    [[ "$line" =~ ^[[:space:]]*# || -z "${line//[[:space:]]/}" ]] && continue
    [[ "$line" == *=* ]] || continue
    key="${line%%=*}"
    value="${line#*=}"
    [[ "$key" =~ ^[A-Za-z_][A-Za-z0-9_]*$ ]] || continue
    # Хашилтад орсон бол хашилтыг авна.
    if [[ "$value" =~ ^\"(.*)\"$ || "$value" =~ ^\'(.*)\'$ ]]; then
      value="${BASH_REMATCH[1]}"
    fi
    export "$key=$value"
  done < "$file"
}
