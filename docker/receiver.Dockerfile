FROM python:3.13.1-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src

WORKDIR /app

RUN groupadd --gid 10001 ccilab \
    && useradd --uid 10001 --gid ccilab --no-create-home --shell /usr/sbin/nologin ccilab \
    && mkdir -p /app/src /app/runtime/state /app/runtime/logs \
    && chown -R ccilab:ccilab /app

COPY --chown=ccilab:ccilab src/event_receiver /app/src/event_receiver
COPY --chown=ccilab:ccilab src/lab_bootstrap /app/src/lab_bootstrap
COPY --chown=ccilab:ccilab src/lab_events /app/src/lab_events

USER 10001:10001

EXPOSE 8081

CMD ["python", "-m", "event_receiver.bootstrap"]

