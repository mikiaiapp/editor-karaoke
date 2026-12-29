FROM python:3.11-slim
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY server.py auth.py db.py trabajos.py herramientas.py youtube.py ultrastar.py ./
COPY procesado ./procesado
COPY static ./static
ENV DATA_DIR=/data PORT=8097 PYTHONUNBUFFERED=1
EXPOSE 8097
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request as r; r.urlopen('http://localhost:8097/api/auth/info', timeout=4)" || exit 1
CMD ["python", "server.py"]
