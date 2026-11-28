from flask import Flask, request, send_file, jsonify
import subprocess
import tempfile
import os
import shutil
import sys
from urllib.parse import urlparse

app = Flask(__name__)

@app.route("/")
def home():
    return "YouTube Downloader API is Running!"

@app.route("/download", methods=["POST"])
def download():

    data = request.get_json(silent=True) or {}
    url = data.get("url", "").strip()

    domain = urlparse(url).hostname or ""

    allowed = [
        "youtube.com",
        "www.youtube.com",
        "m.youtube.com",
        "youtu.be"
    ]

    if domain not in allowed:
        return jsonify({"error": "Invalid YouTube URL"}), 400

    folder = tempfile.mkdtemp()

    try:
        output = os.path.join(folder, "video.%(ext)s")

        command = [
            sys.executable, "-m", "yt_dlp",
            "-f", "best[ext=mp4]/best",
            "--no-playlist",
            "-o", output,
            url
        ]

        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=300
        )

        if result.returncode != 0:
            return jsonify({"error": "Download failed"}), 500

        files = [
            os.path.join(folder, f)
            for f in os.listdir(folder)
        ]

        if not files:
            return jsonify({"error": "Video not found"}), 500

        return send_file(
            files[0],
            as_attachment=True,
            download_name="video.mp4"
        )

    except subprocess.TimeoutExpired:
        return jsonify({"error": "Download timeout"}), 504

    except Exception:
        return jsonify({"error": "Something went wrong"}), 500

    finally:
        pass

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))
