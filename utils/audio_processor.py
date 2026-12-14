import os
# CHANGED: needed to create the temporary cookie file
import tempfile

import yt_dlp
from pydub import AudioSegment

DOWNLOAD_DIR = 'downloades'
os.makedirs(DOWNLOAD_DIR, exist_ok=True)


# ADDED: optional YouTube login cookies, for servers whose IP YouTube blocks
def _write_cookie_file() -> str | None:
    """Return a private temp copy of the configured YouTube cookies, if any.

    YOUTUBE_COOKIES       contents of a Netscape-format cookies.txt (for host secrets)
    YOUTUBE_COOKIES_FILE  path to a cookies.txt file

    yt-dlp writes back to the cookie file, so each download gets its own copy.
    """
    content = os.getenv("YOUTUBE_COOKIES", "")
    path = os.getenv("YOUTUBE_COOKIES_FILE", "")
    if not content.strip() and path:
        with open(path, encoding="utf-8") as f:
            content = f.read()
    if not content.strip():
        return None

    with tempfile.NamedTemporaryFile(
        "w", suffix=".txt", delete=False, encoding="utf-8", newline="\n"
    ) as f:
        f.write(content.strip() + "\n")
    return f.name


# Taking youtube url and getting out the audio file in {.wav} format
def download_youtube_audio(url: str) -> str:
    # Don't add player_skip/skip extractor args or a custom User-Agent here:
    # skipping the webpage/configs/js is what triggers YouTube's bot check.
    # CHANGED: also removed the options that disabled SSL certificate checks,
    # because login cookies must not be sent over an unverified connection.
    ydl_opts = {
        "format": "bestaudio/best",
        "outtmpl": os.path.join(DOWNLOAD_DIR, "%(title)s.%(ext)s"),
        "postprocessors": [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "wav",
                "preferredquality": "192",
            }
        ],
        "quiet": True,
        # ADDED: if the link contains a playlist, download only the single video
        "noplaylist": True,
        # YouTube's JS challenges need an external runtime (deno >= 2.3 or node >= 22)
        # ADDED: enable both runtimes; yt-dlp only enables deno by default
        "js_runtimes": {"deno": {}, "node": {}},
        "socket_timeout": 30,
        "retries": 10,
        "fragment_retries": 10,
        # Use IPv4 only — IPv6 often blocked on cloud servers
        "source_address": "0.0.0.0",
    }

    # ADDED: optional proxy, used only when YTDLP_PROXY is set
    proxy = os.getenv("YTDLP_PROXY", "").strip()
    if proxy:
        ydl_opts["proxy"] = proxy

    # ADDED: use cookies only when YOUTUBE_COOKIES or YOUTUBE_COOKIES_FILE is set
    cookie_file = _write_cookie_file()
    if cookie_file:
        ydl_opts["cookiefile"] = cookie_file

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
    finally:
        # Always delete the temp cookie file, even if the download fails
        if cookie_file:
            os.remove(cookie_file)

    # Final path after the WAV conversion, whatever the source format was
    # CHANGED: ask yt-dlp for the path instead of guessing it by replacing extensions
    return info["requested_downloads"][0]["filepath"]


# Any audio with different extensions(.mp3 etc) converting them into {.wav} format
def convert_to_wav(input_path: str) -> str:
    """Convert any audio/video file to WAV format using pydub."""
    output_path = os.path.splitext(input_path)[0] + "_converted.wav"
    audio = AudioSegment.from_file(input_path)
    audio = audio.set_channels(1).set_frame_rate(16000)  # 16khz
    audio.export(output_path, format="wav")
    return output_path


# Converting large audio into chunks of 10 minutes
def chunks_audio(wav_path: str, chunks_min: int = 10) -> list:
    audio = AudioSegment.from_wav(wav_path)
    chunks_mms = chunks_min * 60 * 1000

    chunks = []

    for i, start in enumerate(range(0, len(audio), chunks_mms)):
        chunk = audio[start:start + chunks_mms]
        chunk_path = f"{wav_path}_chunk_{i}.wav"
        chunk.export(chunk_path, format="wav")
        chunks.append(chunk_path)

    return chunks


# All above functions into single function
def process_input(source: str) -> list:
    if source.startswith("http://") or source.startswith("https://"):
        try:
            wav_path = download_youtube_audio(source)
        except Exception as e:
            # CHANGED: suggest cookies/proxy only when the error really is the bot check
            hint = ""
            if "not a bot" in str(e):
                hint = (
                    "YouTube is asking this server to sign in. Set YOUTUBE_COOKIES "
                    "(or refresh it if expired) or YTDLP_PROXY on the server. "
                )
            raise RuntimeError(
                f"Failed to download YouTube audio. {hint}"
                f"You can also upload the audio file directly instead.\n"
                f"Original error: {e}"
            ) from e
    else:
        wav_path = convert_to_wav(source)

    chunks = chunks_audio(wav_path)
    return chunks