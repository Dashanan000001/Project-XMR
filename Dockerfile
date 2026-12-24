FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
COPY config/requirements.txt config/
RUN --mount=type=secret,id=build_ca if [ -f /run/secrets/build_ca ]; then export PIP_CERT=/run/secrets/build_ca; fi && python -m pip install --no-cache-dir --require-hashes --only-binary=:all: -r requirements.txt && python -m pip check
COPY backend/ backend/
COPY config/*.py config/
COPY dashboard/ dashboard/
COPY database/schema.sql database/
RUN chmod -R a+rX /app
USER 10001:10001
ENV PYTHONDONTWRITEBYTECODE=1 XMR_DATABASE=/data/live.sqlite3 XMR_DEMO_DATABASE=/data/demo.sqlite3 XMR_CONFIG=/private/local.json
CMD ["python","-m","uvicorn","backend.app:create_app","--factory","--host","127.0.0.1","--port","8787","--proxy-headers","--forwarded-allow-ips=127.0.0.1"]
