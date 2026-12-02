FROM python:3.11-slim
WORKDIR /app
COPY shop.py index.html manual.md ./
ENV SHOP_PORT=8896 \
    SHOP_DB=/app/shop.db
EXPOSE 8896
CMD ["python3", "shop.py"]
