FROM python:3.13-slim
WORKDIR /app
COPY exporter.py commit_events.py care_policy.py .
RUN mkdir /data && chown 65532:65532 /data
USER 65532:65532
ENV PYTHONUNBUFFERED=1 OUROBOROS_BIND=0.0.0.0 OUROBOROS_DB=/data/ouroboros.sqlite3 OUROBOROS_CONFIG=/config/config.json
EXPOSE 9109
CMD ["python", "exporter.py"]
