# The house as one image: website, API, MCP server and the daily rounds.
#   docker build -f deploy/Dockerfile -t securifu .
# Both stages start from the same base, fixed by its digest. To take over fixes from there, put in the new digest and build again.
FROM python:3.13-slim-trixie@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f AS parts
ARG WITH_AUTHOR=no
COPY deploy/requirements.txt deploy/requirements-author.txt /tmp/
RUN python -m venv --without-pip /opt/venv \
 && set -- -r /tmp/requirements.txt \
 && if [ "$WITH_AUTHOR" = yes ]; then set -- "$@" -r /tmp/requirements-author.txt; fi \
 && python -m pip --python /opt/venv/bin/python install --no-cache-dir --disable-pip-version-check --root-user-action ignore --require-hashes --only-binary :all: "$@"

FROM python:3.13-slim-trixie@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f
COPY --from=parts /opt/venv /opt/venv
COPY . /app
RUN python -m compileall -q /app/securifu \
 && useradd --uid 10001 --home-dir /data --no-create-home --shell /usr/sbin/nologin house \
 && install -d -o house -g house -m 700 /data
# Python loads code only from /app, which nobody can write to, and never from the folder with the data.
ENV PATH=/opt/venv/bin:$PATH PYTHONPATH=/app PYTHONSAFEPATH=1 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 SECURIFU_MODE=live SECURIFU_DATA=/data
WORKDIR /app
USER 10001:10001
EXPOSE 8000
ENTRYPOINT ["python", "-m", "securifu"]
CMD ["serve", "--host", "0.0.0.0", "--port", "8000"]
