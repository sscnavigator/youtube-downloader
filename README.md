# SSC Navigator yt-dlp API

A small Flask API for retrieving metadata and downloading a single YouTube video.
Use only for videos you own or have permission to download, and comply with YouTube's terms and applicable copyright law.

## Files
- `app.py`: API endpoints
- `requirements.txt`: Python dependencies
- `Dockerfile`: installs FFmpeg and Node.js, then runs the API

## Render setup
1. Push these files to the root of a GitHub repository.
2. In Render, create a **Web Service** connected to that repository.
3. Choose **Docker** as the runtime if Render asks.
4. Leave the Root Directory blank if these files are in the repository root.
5. Add an environment variable:
   - Key: `API_KEY`
   - Value: generate a long random secret (do not share it publicly).
6. Deploy.

## Endpoints
- `GET /health` — public health check
- `POST /info` — metadata (requires `X-API-Key`)
- `POST /download` — download file (requires `X-API-Key`)

Send JSON body:
```json
{"url":"https://youtu.be/VIDEO_ID"}
```

For download, also send:
```json
{"url":"https://youtu.be/VIDEO_ID","height":720}
```

Allowed heights: 360, 480, 720, 1080.

Header:
`X-API-Key: YOUR_SECRET`

## Important limitations
This starter API handles one video per request. Free hosting plans can sleep, limit CPU/RAM/bandwidth, or terminate long requests. Large video downloads may fail or time out. Do not expose your API key in browser-side JavaScript; call this API from your PHP backend instead.
