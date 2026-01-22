# Faceless YouTube Shorts Creator

This project contains a simple web application that helps you automatically generate short‐form videos using an open‑source AI video generator and upload them to a YouTube channel.  The goal is to enable “faceless” content creation: you provide the narration text and keywords, and the server composes a complete video with AI‑generated voice, captions, matching stock footage and background music.

## Overview

* **AI video generation:**  The backend communicates with the open‑source [short‑video‑maker](https://github.com/gyoridavid/short-video-maker) server.  This tool converts your text into narration using Kokoro TTS, searches Pexels for relevant video clips, generates accurate captions with Whisper and stitches everything together into a polished short video【492444150110797†L96-L103】.  The REST API exposes an endpoint (`POST /api/short-video`) where you send a list of scenes (each containing narration text and optional search terms) along with configuration options like music mood.  The server responds with a `videoId`, which you can poll until the video is ready and then download【492444150110797†L392-L435】.

* **Automatic YouTube upload:**  Once the video is generated, the application uses the YouTube Data API to upload it to your channel.  Google’s sample implementation notes that uploads require the `google-api-python-client` library, a `client_secrets.json` file and OAuth 2.0 authorization【277238756196084†L110-L151】.  The script can also set video metadata such as title, description, keywords, category and privacy status【277238756196084†L110-L127】.

* **Faceless channel guidance:**  Producing faceless content offers several advantages: you maintain privacy, avoid the cost of cameras and lighting, and scale production via AI tools.  AI voiceover and video generators make it possible to create engaging videos from simple text prompts【468078138276388†L75-L93】.  Popular faceless niches include motivational videos, horror narrations, finance explainers and educational content【468078138276388†L115-L123】.

## Components

1. **`app.py`** – A Flask server that renders a simple web interface and orchestrates video generation and upload.  When a user submits a script via the form, the server splits the input into scenes, forwards the request to the AI video generator, polls for completion, downloads the resulting video and finally uploads it to YouTube.  Authentication tokens are cached in `token.json` to avoid repeated logins.
2. **`templates/index.html`** – A basic form where you can enter the narration for each scene (one line per scene), optional search terms (also one line per scene), select a background music mood, and supply YouTube metadata (title, description, tags and privacy status).
3. **`static/css/style.css`** – Minimal styling for the page.

## Quick Start

1. **Install dependencies:**

   ```sh
   python -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

2. **Set up the AI video generator:**  Run the `short-video-maker` server according to its instructions (Docker is recommended).  Be sure to configure the `PEXELS_API_KEY` and allocate enough memory (≥3 GB RAM)【492444150110797†L110-L116】.

3. **Configure Google API credentials:**

   * Create a project in the Google Cloud Console, enable the YouTube Data API v3, and create OAuth 2.0 credentials.
   * Save the downloaded JSON file as `client_secrets.json` in the project root (beside `app.py`).  The YouTube upload script requires this file【277238756196084†L146-L151】.
   * The first time you run the server, it will open a browser window asking you to authorize access to your YouTube account.  After authorization, credentials are stored in `token.json`.

4. **Run the server:**

   ```sh
   export SHORT_VIDEO_MAKER_URL=http://localhost:3123  # change if your video generator runs elsewhere
   FLASK_APP=app.py FLASK_ENV=development flask run
   ```

5. **Open the app in your browser:**  Visit `http://127.0.0.1:5000` and fill in the form.  The process may take a few minutes depending on the length of your script and server resources.  When complete, the video will be uploaded to YouTube with the specified metadata.

## Notes

* The server currently uses a simple polling mechanism to wait for the generated video.  For long scripts or heavy servers, you may need to increase the polling interval or add timeouts.
* Video generation is limited to English narration because the underlying Kokoro TTS model only supports English at the moment【492444150110797†L106-L110】.
* If you plan to deploy this in production, secure your endpoints and handle errors appropriately.
