#!/bin/sh
# 一键起一个交付台。机器上只要有 Docker 就够。
set -e
cd "$(dirname "$0")"
mkdir -p data
docker build -t delivery-shop .
docker rm -f delivery-shop >/dev/null 2>&1 || true
docker run -d --name delivery-shop \
  -p 8896:8896 \
  -v "$(pwd)/data:/app" \
  --restart unless-stopped \
  delivery-shop
sleep 1
echo ""
echo "跑起来了：http://127.0.0.1:8896/"
echo "管理员口令在：$(pwd)/data/admin.token"
echo "把 qr.png 放进 $(pwd)/data/ 就是你的收款码"
echo ""
echo "前面挂 Nginx 反代并配好 HTTPS 就能对外："
echo "  location / { proxy_pass http://127.0.0.1:8896; proxy_set_header Host \$host; }"
echo ""
echo "停：docker stop delivery-shop"
