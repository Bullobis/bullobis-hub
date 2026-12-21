#!/usr/bin/env bash
# 发布 dist/ 到 Cloudflare Pages 项目 bullobis-hub。
# 需要环境变量：CLOUDFLARE_API_TOKEN、CLOUDFLARE_ACCOUNT_ID（可选，默认用下面的账户 ID）
set -euo pipefail

cd "$(dirname "$0")/.."

if [[ -z "${CLOUDFLARE_API_TOKEN:-}" ]]; then
  echo "缺少 CLOUDFLARE_API_TOKEN，先 export 再运行" >&2
  exit 1
fi

export CLOUDFLARE_ACCOUNT_ID="${CLOUDFLARE_ACCOUNT_ID:-567a1fff2d22ba47783dd6b710640629}"
export WRANGLER_SEND_METRICS=false
export CI=true

wrangler pages deploy dist \
  --project-name=bullobis-hub \
  --branch=main \
  --commit-dirty=true \
  --commit-message="${1:-update repo index}"