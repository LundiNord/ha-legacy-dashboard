# This image covers amd64 and aarch64; Supervisor passes no BUILD_FROM.
ARG BUILD_FROM=ghcr.io/home-assistant/base:3.22
FROM ${BUILD_FROM}
RUN apk add --no-cache python3 py3-aiohttp py3-markdown py3-pillow tzdata
COPY app /app
WORKDIR /app
CMD ["python3", "-u", "/app/server.py"]
