import os
import time
import json
from pathlib import Path

import requests
from flask import Flask, render_template, request, redirect, url_for, flash

# Optional Google API imports. These are imported lazily in the upload function
# because the dependencies are large and may not be installed in all
# environments. When installing from requirements.txt these will be
# available.
try:
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload
    from google_auth_oauthlib.flow import InstalledAppFlow
    from google.oauth2.credentials import Credentials
except Exception:
    # If the Google client libraries are not installed, the upload_to_youtube
    # function will raise an informative error.
    build = None
    MediaFileUpload = None
    InstalledAppFlow = None
    Credentials = None


app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "supersecretkey")

# Base URL of the short‑video‑maker service.  You can override this with an
# environment variable when deploying the app.
SHORT_VIDEO_MAKER_URL = os.environ.get("SHORT_VIDEO_MAKER_URL", "http://localhost:3123")

# OAuth scope for uploading videos to YouTube.
SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]


def get_youtube_service():
    """Authorize the user and return an authenticated YouTube API client.

    This function handles OAuth 2.0 by reading `client_secrets.json` from the
    project root.  On the first run it launches a local server to perform the
    authorization flow.  The resulting credentials are cached in `token.json`
    for future runs.  See the YouTube Data API documentation for more details【277238756196084†L110-L151】.
    """
    if build is None:
        raise RuntimeError(
            "Google API client libraries are not installed. Please install the dependencies "
            "listed in requirements.txt to enable YouTube uploads."
        )

    creds = None
    token_path = Path("token.json")
    if token_path.exists():
        creds = Credentials.from_authorized_user_file(str(token_path), SCOPES)
    # If there are no (valid) credentials available, let the user log in.
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(requests.Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file("client_secrets.json", SCOPES)
            creds = flow.run_local_server(port=0)
        # Save the credentials for the next run
        with open(token_path, "w") as token_file:
            token_file.write(creds.to_json())
    youtube = build("youtube", "v3", credentials=creds)
    return youtube


def upload_to_youtube(file_path: str, title: str, description: str, tags: list, category: str, privacy_status: str):
    """Upload a video to YouTube and return the API response.

    Parameters
    ----------
    file_path : str
        Path to the video file on disk.
    title : str
        Title of the YouTube video.
    description : str
        Description of the video.
    tags : list
        List of tags (keywords) for the video.
    category : str
        YouTube video category ID.  '22' corresponds to People & Blogs【277238756196084†L209-L214】.
    privacy_status : str
        Privacy status of the video: 'public', 'private' or 'unlisted'【277238756196084†L220-L223】.

    Returns
    -------
    dict
        The response from the YouTube API.  Contains the uploaded video's ID.
    """
    youtube = get_youtube_service()
    body = {
        "snippet": {
            "title": title,
            "description": description,
            "tags": tags,
            "categoryId": category,
        },
        "status": {
            "privacyStatus": privacy_status,
        },
    }
    media = MediaFileUpload(file_path, chunksize=-1, resumable=True)
    # The 'part' parameter must match the keys present in the body
    insert_request = youtube.videos().insert(
        part="snippet,status",
        body=body,
        media_body=media,
    )
    response = None
    while response is None:
        status, response = insert_request.next_chunk()
        if status:
            # Print upload progress to server logs
            print(f"Upload progress: {int(status.progress() * 100)}%")
    return response


def create_short_video(scenes: list, music: str, padding_back: int = 1500) -> str:
    """Send a request to the short‑video‑maker server to create a video.

    Returns the `videoId` string that identifies the generated video【492444150110797†L392-L410】.
    """
    payload = {
        "scenes": scenes,
        "config": {
            "paddingBack": padding_back,
            "music": music,
        },
    }
    response = requests.post(f"{SHORT_VIDEO_MAKER_URL}/api/short-video", json=payload)
    response.raise_for_status()
    data = response.json()
    return data["videoId"]


def wait_for_video_ready(video_id: str, poll_interval: int = 5, timeout: int = 900) -> bool:
    """Poll the video status until it's ready or the timeout is reached.

    Returns True if the video becomes ready, False otherwise.
    """
    status_url = f"{SHORT_VIDEO_MAKER_URL}/api/short-video/{video_id}/status"
    elapsed = 0
    while elapsed < timeout:
        try:
            resp = requests.get(status_url)
            resp.raise_for_status()
            status = resp.json().get("status")
        except Exception as err:
            print(f"Error checking status: {err}")
            status = None
        if status == "ready":
            return True
        time.sleep(poll_interval)
        elapsed += poll_interval
    return False


def download_video(video_id: str, target_dir: Path) -> Path:
    """Download the generated video to the target directory and return the file path."""
    download_url = f"{SHORT_VIDEO_MAKER_URL}/api/short-video/{video_id}"
    resp = requests.get(download_url)
    resp.raise_for_status()
    target_dir.mkdir(parents=True, exist_ok=True)
    file_path = target_dir / f"{video_id}.mp4"
    with open(file_path, "wb") as f:
        f.write(resp.content)
    return file_path


@app.route("/")
def index():
    """Render the form for creating a new short video."""
    # For convenience, fetch available music tags from the video generator
    music_tags = []
    try:
        resp = requests.get(f"{SHORT_VIDEO_MAKER_URL}/api/music-tags")
        if resp.status_code == 200:
            music_tags = resp.json()
    except Exception:
        pass
    # Provide a small default list if the request fails
    if not music_tags:
        music_tags = [
            "happy",
            "chill",
            "excited",
            "melancholic",
            "dark",
        ]
    return render_template("index.html", music_tags=music_tags)


@app.route("/generate", methods=["POST"])
def generate():
    """Handle form submission and orchestrate video generation and upload."""
    # Extract form fields
    script_text = request.form.get("script", "").strip()
    search_text = request.form.get("search_terms", "").strip()
    music = request.form.get("music", "chill")
    title = request.form.get("title", "AI Short Video")
    description = request.form.get("description", "")
    tags_str = request.form.get("tags", "")
    category = request.form.get("category", "22")  # default People & Blogs
    privacy = request.form.get("privacy", "unlisted")

    if not script_text:
        flash("Please enter at least one line of narration text.")
        return redirect(url_for("index"))

    script_lines = [line.strip() for line in script_text.splitlines() if line.strip()]
    search_lines = [line.strip() for line in search_text.splitlines()] if search_text else []

    scenes = []
    for idx, text in enumerate(script_lines):
        search_terms_line = search_lines[idx] if idx < len(search_lines) else ""
        # Split search terms by comma or whitespace
        terms = [term.strip() for term in search_terms_line.split(",") if term.strip()] if search_terms_line else []
        scenes.append({"text": text, "searchTerms": terms})

    try:
        # Create the short video
        video_id = create_short_video(scenes, music)
    except Exception as err:
        flash(f"Failed to initiate video creation: {err}")
        return redirect(url_for("index"))

    # Wait until the video is ready
    ready = wait_for_video_ready(video_id)
    if not ready:
        flash("Video generation timed out. Please try again later.")
        return redirect(url_for("index"))

    # Download the finished video into a temporary directory
    output_dir = Path("generated_videos")
    try:
        video_path = download_video(video_id, output_dir)
    except Exception as err:
        flash(f"Failed to download the generated video: {err}")
        return redirect(url_for("index"))

    # Parse tags
    tags = [t.strip() for t in tags_str.split(",") if t.strip()] if tags_str else []

    # Attempt upload to YouTube
    youtube_response = None
    try:
        youtube_response = upload_to_youtube(
            file_path=str(video_path),
            title=title,
            description=description,
            tags=tags,
            category=category,
            privacy_status=privacy,
        )
    except Exception as err:
        flash(f"Video generated but failed to upload to YouTube: {err}")
        return redirect(url_for("index"))

    # Extract YouTube video ID from API response
    youtube_id = youtube_response.get("id") if youtube_response else None
    youtube_url = f"https://youtu.be/{youtube_id}" if youtube_id else None

    return render_template(
        "result.html",
        video_id=video_id,
        video_file=video_path.name,
        youtube_url=youtube_url,
    )


if __name__ == "__main__":
    app.run(debug=True)