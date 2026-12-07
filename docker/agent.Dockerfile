FROM python:3.13.1-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src

WORKDIR /app

COPY requirements.txt /app/requirements.txt

RUN pip install --no-cache-dir --disable-pip-version-check -r /app/requirements.txt

RUN groupadd --gid 10001 ccilab \
    && useradd --uid 10001 --gid ccilab --no-create-home --shell /usr/sbin/nologin ccilab \
    && mkdir -p /app/src /app/runtime/state /app/runtime/logs /app/fixtures \
    && chown -R ccilab:ccilab /app

COPY --chown=ccilab:ccilab src/cci_lab /app/src/cci_lab
COPY --chown=ccilab:ccilab src/lab_bootstrap /app/src/lab_bootstrap
COPY --chown=ccilab:ccilab src/lab_events /app/src/lab_events

USER 10001:10001

EXPOSE 8080

CMD ["python", "-m", "cci_lab.bootstrap"]

