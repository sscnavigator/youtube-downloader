import os
import re
import shutil
import tempfile
from pathlib import Path
from urllib.parse import urlparse

from flask import Flask, jsonify, request, send_file, after_this_request
import yt_dlp

app = Flask(__name__)

API_KEY = os.environ.get("API_KEY", "")
MAX_HEIGHTS = {360, 480, 720, 1080}


def check_api_key():
    # Configure API_KEY in Render before using the API.
    if not API_KEY:
        return jsonify({"error": "Server API_KEY is not configured."}), 500
    supplied = request.headers.get("X-API-Key", "")
    if supplied != API_KEY:
        return jsonify({"error": "Unauthorized"}), 401
    return None


def valid_youtube_url(value):
    if not isinstance(value, str) or len(value) > 2000:
        return False
    try:
        parsed = urlparse(value)
        host = (parsed.hostname or "").lower()
        allowed = {
            "youtube.com", "www.youtube.com", "m.youtube.com",
            "music.youtube.com", "youtu.be"
        }
        return parsed.scheme == "https" and host in allowed
    except Exception:
        return False


@app.get("/")
def home():
    return jsonify({
        "service": "SSC Navigator YouTube Metadata API",
        "status": "online",
        "endpoints": ["/health", "/info", "/download"]
    })


@app.get("/health")
def health():
    return jsonify({"status": "ok"})


@app.post("/info")
def info():
    auth_error = check_api_key()
    if auth_error:
        return auth_error

    data = request.get_json(silent=True) or {}
    url = data.get("url")
    if not valid_youtube_url(url):
        return jsonify({"error": "Please provide a valid https YouTube video URL."}), 400

    options = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "noplaylist": True,
        "extract_flat": False,
    }

    try:
        with yt_dlp.YoutubeDL(options) as ydl:
            result = ydl.extract_info(url, download=False)

        heights = sorted({
            f.get("height") for f in result.get("formats", [])
            if f.get("height") and f.get("vcodec") != "none"
        })

        return jsonify({
            "id": result.get("id"),
            "title": result.get("title"),
            "uploader": result.get("uploader"),
            "duration_seconds": result.get("duration"),
            "thumbnail": result.get("thumbnail"),
            "available_heights": heights,
            "note": "Only download videos you own or are authorized to download."
        })
    except Exception as exc:
        return jsonify({"error": "Could not retrieve video information.", "details": str(exc)[:500]}), 502


@app.post("/download")
def download():
    auth_error = check_api_key()
    if auth_error:
        return auth_error

    data = request.get_json(silent=True) or {}
    url = data.get("url")
    height = data.get("height", 720)

    if not valid_youtube_url(url):
        return jsonify({"error": "Please provide a valid https YouTube video URL."}), 400

    try:
        height = int(height)
    except (TypeError, ValueError):
        return jsonify({"error": "height must be one of 360, 480, 720, 1080."}), 400

    if height not in MAX_HEIGHTS:
        return jsonify({"error": "height must be one of 360, 480, 720, 1080."}), 400

    temp_dir = tempfile.mkdtemp(prefix="sscn-")
    output_template = str(Path(temp_dir) / "%(id)s.%(ext)s")

    # Prefer MP4 video + M4A audio where available; fall back to best
    # compatible formats at or below the requested height.
    format_selector = (
        f"bv*[height<={height}][ext=mp4]+ba[ext=m4a]/"
        f"b[height<={height}][ext=mp4]/"
        f"bv*[height<={height}]+ba/b[height<={height}]"
    )

    options = {
        "format": format_selector,
        "outtmpl": output_template,
        "merge_output_format": "mp4",
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "restrictfilenames": True,
        "overwrites": True,
    }

    try:
        with yt_dlp.YoutubeDL(options) as ydl:
            ydl.extract_info(url, download=True)

        candidates = [
            p for p in Path(temp_dir).iterdir()
            if p.is_file() and not p.name.endswith((".part", ".ytdl"))
        ]
        if not candidates:
            raise RuntimeError("The downloaded media file was not created.")

        media_file = max(candidates, key=lambda p: p.stat().st_size)
        if media_file.suffix.lower() not in {".mp4", ".mkv", ".webm", ".mov"}:
            raise RuntimeError("Downloaded file has an unexpected format.")

        @after_this_request
        def cleanup(response):
            # The response is streamed; cleanup is also registered on close below.
            return response

        response = send_file(
            media_file,
            as_attachment=True,
            download_name=media_file.name,
            mimetype="application/octet-stream",
            conditional=False,
        )
        response.call_on_close(lambda: shutil.rmtree(temp_dir, ignore_errors=True))
        return response

    except Exception as exc:
        shutil.rmtree(temp_dir, ignore_errors=True)
        return jsonify({
            "error": "Download failed.",
            "details": str(exc)[:700],
            "hint": "Check Render logs. Large videos may exceed free-service time or resource limits."
        }), 502


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "10000")))
