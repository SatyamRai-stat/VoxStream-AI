FROM python:3.11-slim

RUN apt-get update && apt-get install -y \
    ffmpeg \
    git \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# JavaScript runtime yt-dlp needs to solve YouTube's challenges
# ADDED: copies only the deno binary from the official image
COPY --from=denoland/deno:bin /deno /usr/local/bin/deno

WORKDIR /app

COPY . .

RUN pip install --upgrade pip
RUN pip install -r requirements.txt

# Always use latest yt-dlp — YouTube frequently breaks older versions
# CHANGED: [default] also installs yt-dlp-ejs, the YouTube challenge solver scripts
RUN pip install --upgrade "yt-dlp[default]"

EXPOSE 7860

CMD ["python", "-m", "api.server"]