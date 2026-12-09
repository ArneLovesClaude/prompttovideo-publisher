# PromptToVideo Publisher

Private, non-commercial tool used by a single creator to publish their own short videos to their own YouTube channel via the YouTube Data API v3.

- Website: https://arnelovesclaude.github.io/prompttovideo-publisher/
- Privacy policy: https://arnelovesclaude.github.io/prompttovideo-publisher/privacy.html
- Complete upload script: [`code/upload.py`](code/upload.py)

## How it works

1. The operator writes an idea (prompt) for a video.
2. On the operator's own server the video is produced and reviewed by the operator.
3. `upload.py` uploads the finished file with title, description, tags, privacy status and optional scheduled publish time via `videos.insert` (resumable upload).

OAuth scopes: `youtube.upload`, `youtube.readonly` (only to show which channel is connected).
Credentials (`client_secret.json`, `token.json`) stay on the operator's server and are not part of this repository.

## Usage

```
python upload.py auth                      # one-time Google sign-in, stores token.json
python upload.py whoami                    # shows the connected channel
python upload.py upload video.mp4 --title "..." --description "..." --tags "a,b" --privacy private
python upload.py upload video.mp4 --title "..." --publish-at 2026-12-24T18:00:00+01:00
```

Requirements: `pip install google-api-python-client google-auth-oauthlib`
