FROM python:3.12-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg ca-certificates curl unzip \
    && curl -fsSL https://deno.land/install.sh | DENO_INSTALL=/usr/local sh \
    && curl -L https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp -o /usr/local/bin/yt-dlp \
    && chmod a+rx /usr/local/bin/yt-dlp \
    && apt-get purge -y --auto-remove unzip \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

ENV PATH="/usr/local/bin:${PATH}"

WORKDIR /app

COPY download_wav.py .
COPY web/server.py web/server.py
COPY web/production.py web/production.py
COPY playlist-tiec.json playlist-tiec.json

RUN mkdir -p /app/output

ENV API_ONLY=1
ENV HOST=0.0.0.0
ENV PORT=8080
ENV YTDLP_PLAYER_CLIENTS=tv_embedded,web,mweb
ENV MAX_DURATION_SEC=1200
ENV RATE_LIMIT_PER_HOUR=10
ENV OUTPUT_TTL_HOURS=24

EXPOSE 8080

CMD ["python3", "web/server.py"]