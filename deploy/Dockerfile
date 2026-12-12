# kakaomap-mcp 단독 컨테이너 (HTTP + Bearer). 저장소 루트에서: docker build -f deploy/Dockerfile -t kakaomap-mcp .
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1 \
    KAKAOMAP_QUOTA_STATE_FILE=/data/quota.json
COPY pyproject.toml README.md LICENSE /src/
COPY src /src/src
RUN pip install /src && rm -rf /src && useradd -r -u 10001 app && mkdir /data && chown app /data
USER app
VOLUME /data
EXPOSE 7985
# 루프백 밖에서 들으므로 KAKAOMAP_HTTP_BEARER(_FILE)가 꼭 있어야 뜬다
ENTRYPOINT ["kakaomap-mcp", "--http", "--host", "0.0.0.0", "--port", "7985"]
