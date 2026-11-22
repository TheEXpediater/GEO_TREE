#!/bin/sh
set -eu

lock_hash="$(sha256sum package-lock.json | cut -d' ' -f1)"
installed_hash="$(cat node_modules/.vane-package-lock-sha256 2>/dev/null || true)"
if [ "$lock_hash" != "$installed_hash" ] || [ ! -x node_modules/.bin/vite ]; then
  echo "Installing web dependencies into the Docker-managed node_modules volume..."
  npm ci --no-fund --no-audit
  printf '%s' "$lock_hash" > node_modules/.vane-package-lock-sha256
fi

exec npm run dev -- --host 0.0.0.0
