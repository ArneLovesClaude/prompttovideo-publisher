#!/usr/bin/env python3
"""PromptToVideo Publisher – Upload-Skript für den eigenen Server.

  upload.py auth                      einmalig bei Google anmelden (Token holen)
  upload.py whoami                    zeigt, mit welchem Kanal der Token verbunden ist
  upload.py upload VIDEO --title ...  Video hochladen

Dateien (im Ordner dieses Skripts):
  client_secret.json   OAuth-Client aus der Google Cloud Console
  token.json           Zugangstoken (wird von "auth" angelegt, chmod 600)
"""
import argparse
import os
import sys
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload

BASE = Path(__file__).resolve().parent
CLIENT_SECRET = BASE / "client_secret.json"
TOKEN = BASE / "token.json"
SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
]
AUTH_PORT = 53682


def save_token(creds):
    TOKEN.write_text(creds.to_json())
    os.chmod(TOKEN, 0o600)


def cmd_auth(_args):
    """OAuth-Login. Wartet auf localhost:AUTH_PORT auf Googles Redirect und
    ignoriert fremde Anfragen (falscher oder fehlender state), statt abzubrechen."""
    import wsgiref.simple_server
    from urllib.parse import parse_qs

    flow = InstalledAppFlow.from_client_secrets_file(str(CLIENT_SECRET), SCOPES)
    flow.redirect_uri = f"http://localhost:{AUTH_PORT}/"
    url, state = flow.authorization_url(access_type="offline", prompt="consent")
    print(f"Lausche auf localhost:{AUTH_PORT}. Per SSH-Tunnel weiterleiten und die URL im Browser öffnen.", flush=True)
    print("AUTH-URL:", url, flush=True)

    result = {}

    def app(environ, start_response):
        qs = parse_qs(environ.get("QUERY_STRING", ""))
        if qs.get("state", [None])[0] != state or "code" not in qs:
            start_response("404 Not Found", [("Content-Type", "text/plain; charset=utf-8")])
            return [b"Nicht die erwartete Anmeldung."]
        result["uri"] = f"http://localhost:{AUTH_PORT}{environ.get('PATH_INFO', '/')}?{environ['QUERY_STRING']}"
        start_response("200 OK", [("Content-Type", "text/html; charset=utf-8")])
        return ["<h1>Fertig! Du kannst dieses Fenster schließen.</h1>".encode()]

    class QuietHandler(wsgiref.simple_server.WSGIRequestHandler):
        def log_message(self, *a):
            pass

    server = wsgiref.simple_server.make_server("127.0.0.1", AUTH_PORT, app, handler_class=QuietHandler)
    while "uri" not in result:
        server.handle_request()
    server.server_close()

    flow.fetch_token(authorization_response=result["uri"].replace("http://", "https://", 1))
    creds = flow.credentials
    save_token(creds)
    print("Token gespeichert:", TOKEN)
    print_channel(creds)


def load_creds():
    if not TOKEN.exists():
        sys.exit("Kein token.json – zuerst 'upload.py auth' ausführen.")
    creds = Credentials.from_authorized_user_file(str(TOKEN), SCOPES)
    if not creds.valid:
        if creds.expired and creds.refresh_token:
            creds.refresh(Request())
            save_token(creds)
        else:
            sys.exit("Token ungültig – 'upload.py auth' erneut ausführen.")
    return creds


def print_channel(creds):
    yt = build("youtube", "v3", credentials=creds)
    items = yt.channels().list(part="snippet", mine=True).execute().get("items", [])
    if not items:
        print("Achtung: Mit diesem Konto ist kein YouTube-Kanal verbunden.")
    for ch in items:
        print(f"Kanal: {ch['snippet']['title']} (https://www.youtube.com/channel/{ch['id']})")


def cmd_whoami(_args):
    print_channel(load_creds())


def cmd_upload(args):
    video = Path(args.video)
    if not video.is_file():
        sys.exit(f"Datei nicht gefunden: {video}")
    body = {
        "snippet": {
            "title": args.title[:100],
            "description": args.description,
            "tags": [t.strip() for t in args.tags.split(",") if t.strip()],
            "categoryId": args.category,
            "defaultLanguage": args.language,
        },
        "status": {
            "privacyStatus": args.privacy,
            "selfDeclaredMadeForKids": False,
            "containsSyntheticMedia": args.synthetic,
        },
    }
    if args.publish_at:
        body["status"]["privacyStatus"] = "private"
        body["status"]["publishAt"] = args.publish_at

    yt = build("youtube", "v3", credentials=load_creds())
    media = MediaFileUpload(str(video), chunksize=8 * 1024 * 1024, resumable=True)
    request = yt.videos().insert(part="snippet,status", body=body, media_body=media)
    response = None
    try:
        while response is None:
            status, response = request.next_chunk(num_retries=5)
            if status:
                print(f"Hochgeladen: {int(status.progress() * 100)} %", flush=True)
    except HttpError as e:
        sys.exit(f"Upload fehlgeschlagen: {e}")
    vid = response["id"]
    print(f"Fertig: https://youtu.be/{vid}  (Status: {response['status']['privacyStatus']})")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("auth").set_defaults(func=cmd_auth)
    sub.add_parser("whoami").set_defaults(func=cmd_whoami)
    u = sub.add_parser("upload")
    u.add_argument("video")
    u.add_argument("--title", required=True)
    u.add_argument("--description", default="")
    u.add_argument("--tags", default="", help="Komma-getrennt")
    u.add_argument("--category", default="22", help="22 = People & Blogs, 24 = Entertainment, 28 = Science & Tech")
    u.add_argument("--language", default="de")
    u.add_argument("--privacy", default="private", choices=["private", "unlisted", "public"])
    u.add_argument("--publish-at", help="Geplante Veröffentlichung, ISO 8601, z. B. 2026-12-24T18:00:00+01:00")
    u.add_argument("--synthetic", action="store_true", help="Als KI-generierter/realistisch veränderter Inhalt kennzeichnen")
    u.set_defaults(func=cmd_upload)
    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
