FROM python:3.12-slim
WORKDIR /app
COPY server.py staples.json ./
COPY web ./web
ENV DATA_DIR=/data PORT=8000 PYTHONUNBUFFERED=1
VOLUME /data
EXPOSE 8000
RUN useradd -r -u 10001 app && mkdir /data && chown app /data
USER app
CMD ["python", "server.py"]
