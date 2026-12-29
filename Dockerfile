FROM python:3.12-slim
WORKDIR /app
COPY server.py ultrastar.py ./
COPY static ./static
ENV KARAOKE_DIR=/karaoke DATA_DIR=/data PORT=8097 PYTHONUNBUFFERED=1
EXPOSE 8097
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request as r; r.urlopen('http://localhost:8097/api/canciones', timeout=4)" || exit 1
CMD ["python", "server.py"]
