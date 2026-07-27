FROM python:3.12.13-slim-bookworm

ARG MAIL2PATCH_WHEEL=dist/mail2patch-0.1.0-py3-none-any.whl

RUN groupadd --system mail2patch \
    && useradd --system --gid mail2patch --home-dir /opt/mail2patch mail2patch \
    && mkdir -p /data /opt/mail2patch/examples/mail \
    && chown -R mail2patch:mail2patch /data /opt/mail2patch

COPY ${MAIL2PATCH_WHEEL} /tmp/mail2patch-0.1.0-py3-none-any.whl
RUN python -m pip install --no-cache-dir /tmp/mail2patch-0.1.0-py3-none-any.whl \
    && rm /tmp/mail2patch-0.1.0-py3-none-any.whl

COPY --chown=mail2patch:mail2patch examples/mail/ /opt/mail2patch/examples/mail/

USER mail2patch
WORKDIR /opt/mail2patch
VOLUME ["/data"]
EXPOSE 8765

HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8765/health', timeout=2).read()"

CMD ["mail2patch", "--workspace", "/data", "serve", "--host", "0.0.0.0", "--port", "8765"]
