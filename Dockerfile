FROM python:3.12-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg ca-certificates curl \
    && curl -L https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp -o /usr/local/bin/yt-dlp \
    && chmod a+rx /usr/local/bin/yt-dlp \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY download_wav.py .
COPY web/server.py web/server.py
COPY playlist-tiec.json playlist-tiec.json

RUN mkdir -p /app/output

ENV API_ONLY=1
ENV HOST=0.0.0.0
ENV PORT=8080
ENV ALLOWED_ORIGINS=*

EXPOSE 8080

CMD ["python3", "web/server.py"]