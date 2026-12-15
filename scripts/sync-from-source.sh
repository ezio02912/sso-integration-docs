#!/usr/bin/env bash
# Đồng bộ tài liệu từ repo nguồn (demo/hrm-sso-sync/docs) sang repo này.
# Dùng: scripts/sync-from-source.sh <đường dẫn tới demo/hrm-sso-sync/docs>
set -euo pipefail
SRC="${1:?Cần đường dẫn tới thư mục demo/hrm-sso-sync/docs của repo nguồn}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cp "$SRC"/TICH_HOP_PMQLNS.md "$SRC"/TICH_HOP_UNG_DUNG_SSO.md "$ROOT/docs/"
cp "$SRC"/site/build.py "$SRC"/site/template.html "$SRC"/site/style.css "$SRC"/site/app.js "$ROOT/site/"
echo "Đã đồng bộ. Kiểm tra bằng: git -C \"$ROOT\" diff --stat"
