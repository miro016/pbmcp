FROM python:3.13-alpine
WORKDIR /app
COPY app.py index.html ./
RUN mkdir -p /data && adduser -D -u 10001 app && chown -R app:app /data /app
USER app
ENV PORT=8000 DB_PATH=/data/phonebook.db PYTHONUNBUFFERED=1
EXPOSE 8000
VOLUME ["/data"]
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 CMD wget -qO- http://127.0.0.1:8000/health || exit 1
CMD ["python", "app.py"]
