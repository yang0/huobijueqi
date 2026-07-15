#!/usr/bin/env python3
"""Batch upload videos to YouTube using youtubeuploader."""

import argparse, json, os, re, subprocess, sys, glob

UPLOADER = r"G:\tools\youtubeuploader\youtubeuploader.exe"
SECRETS = r"G:\tools\youtubeuploader\client_secrets.json"
TOKEN = r"G:\tools\youtubeuploader\request.token"
ROOT = os.path.dirname(os.path.abspath(__file__))
META_FILE = os.path.join(ROOT, "episodes", "upload-meta.md")
PLAYLIST_NAME = "货币崛起"

# Cached playlist ID
_PLAYLIST_ID_CACHE = None


def parse_episodes(s):
    """Parse '1,3-5,10' -> [1, 3, 4, 5, 10]"""
    nums = set()
    for part in s.split(","):
        part = part.strip()
        if not part:
            continue
        m = re.match(r"^(\d+)-(\d+)$", part)
        if m:
            nums.update(range(int(m.group(1)), int(m.group(2)) + 1))
        elif part.isdigit():
            nums.add(int(part))
        else:
            print(f"WARNING: skipping invalid part '{part}'", file=sys.stderr)
    return sorted(nums)


def find_episode_dir(num):
    """Find episode directory by number."""
    pat = f"ep{num:02d}-*"
    for root, dirs, _ in os.walk(os.path.join(ROOT, "episodes")):
        for d in dirs:
            if d.startswith(f"ep{num:02d}-"):
                return os.path.join(root, d)
    return None


def find_outro(ep_dir):
    """Find the with-outro mp4 file."""
    output_dir = os.path.join(ep_dir, "output")
    # Try glob for *with-outro*
    files = glob.glob(os.path.join(output_dir, "*with-outro*"))
    if files:
        return files[0]
    # Try exact pattern
    epn = re.search(r"ep(\d+)", os.path.basename(ep_dir)).group(1)
    f = os.path.join(output_dir, f"EP{epn}.zh-with-outro.mp4")
    return f if os.path.isfile(f) else None


def find_srt(ep_dir):
    """Find Chinese SRT file."""
    for cand in [
        os.path.join(ep_dir, "narration-zh.srt"),
        os.path.join(ep_dir, "media", "audio", "narration-zh.srt"),
        os.path.join(ep_dir, "subtitles", "narration-zh.srt"),
        os.path.join(ep_dir, "audio", "narration-zh.srt"),
    ]:
        if os.path.isfile(cand):
            return cand
    return None


def find_cover(ep_dir, num):
    """Find cover image."""
    output_dir = os.path.join(ep_dir, "output")
    for cand in [
        os.path.join(output_dir, f"cover_ep{num:02d}.jpg"),
        os.path.join(output_dir, f"cover_ep{num:02d}.png"),
        os.path.join(output_dir, f"cover_ep{num}.png"),
        os.path.join(output_dir, f"ep{num:02d}_cover.png"),
        os.path.join(output_dir, f"cover_ep{num:02d}.webp"),
    ]:
        if os.path.isfile(cand):
            return cand
    return None


def load_metadata():
    """Parse upload-meta.md and return dict {num: {title, desc, tags}}."""
    if not os.path.isfile(META_FILE):
        return {}
    with open(META_FILE, "r", encoding="utf-8") as f:
        content = f.read()

    episodes = {}
    # Split by section headers
    sections = re.split(r"\n## EP(\d+) - ", content)
    # First element is preamble, then pairs of (num, text)
    for i in range(1, len(sections), 2):
        num = int(sections[i])
        text = sections[i + 1] if i + 1 < len(sections) else ""
        
        meta = {}
        # Extract title
        tm = re.search(r"\*\*title:\*\*\s*(.+)", text)
        if tm: meta["title"] = tm.group(1).strip()
        # Extract tags
        gm = re.search(r"\*\*tags:\*\*\s*(.+)", text)
        if gm: meta["tags"] = gm.group(1).strip()
        # Extract desc (between **desc:** and **tags:**)
        dm = re.search(r"\*\*desc:\*\*\s*\n(.*?)(?=\n\*\*tags:)", text, re.DOTALL)
        if dm: meta["desc"] = dm.group(1).strip()
        # Extract schedule
        sm = re.search(r"\*\*schedule:\*\*\s*(.+)", text)
        if sm: meta["schedule"] = sm.group(1).strip()
        
        if meta.get("title"):
            episodes[num] = meta

    return episodes


def get_playlist_id():
    """Auto-discover or create the playlist using YouTube API."""
    global _PLAYLIST_ID_CACHE
    if _PLAYLIST_ID_CACHE:
        return _PLAYLIST_ID_CACHE

    if not os.path.isfile(TOKEN) or not os.path.isfile(SECRETS):
        print("WARNING: Cannot auto-detect playlist (missing token/secrets)")
        return ""

    try:
        import json
        from google.oauth2.credentials import Credentials
        from googleapiclient.discovery import build

        with open(TOKEN, "r", encoding="utf-8") as f:
            tok = json.load(f)
        with open(SECRETS, "r", encoding="utf-8") as f:
            sec = json.load(f)
        web = sec.get("web", sec.get("installed", {}))

        creds = Credentials(
            token=tok["access_token"],
            refresh_token=tok.get("refresh_token"),
            token_uri="https://oauth2.googleapis.com/token",
            client_id=web["client_id"],
            client_secret=web["client_secret"],
            scopes=["https://www.googleapis.com/auth/youtube"],
        )
        youtube = build("youtube", "v3", credentials=creds)

        # Search for existing playlist
        resp = youtube.playlists().list(part="snippet", mine=True, maxResults=50).execute()
        for item in resp.get("items", []):
            if item["snippet"]["title"] == PLAYLIST_NAME:
                _PLAYLIST_ID_CACHE = item["id"]
                print(f"Playlist found: {PLAYLIST_NAME} ({_PLAYLIST_ID_CACHE})")
                return _PLAYLIST_ID_CACHE

        # Create if not found
        create = youtube.playlists().insert(
            part="snippet,status",
            body={
                "snippet": {"title": PLAYLIST_NAME, "description": "从货币起源到全球金融"},
                "status": {"privacyStatus": "public"},
            },
        ).execute()
        _PLAYLIST_ID_CACHE = create["id"]
        print(f"Playlist created: {PLAYLIST_NAME} ({_PLAYLIST_ID_CACHE})")
        return _PLAYLIST_ID_CACHE

    except Exception as e:
        print(f"WARNING: Failed to get playlist ID: {e}")
        return ""


def get_youtube():
    """Get authenticated YouTube API client."""
    if not os.path.isfile(TOKEN) or not os.path.isfile(SECRETS):
        return None
    try:
        import json
        from google.oauth2.credentials import Credentials
        from googleapiclient.discovery import build
        with open(TOKEN, "r", encoding="utf-8") as f:
            tok = json.load(f)
        with open(SECRETS, "r", encoding="utf-8") as f:
            sec = json.load(f)
        web = sec.get("web", sec.get("installed", {}))
        creds = Credentials(
            token=tok["access_token"],
            refresh_token=tok.get("refresh_token"),
            token_uri="https://oauth2.googleapis.com/token",
            client_id=web["client_id"],
            client_secret=web["client_secret"],
            scopes=["https://www.googleapis.com/auth/youtube"],
        )
        return build("youtube", "v3", credentials=creds)
    except:
        return None


def schedule_video(video_id, publish_at):
    """Set video to publish at a specific time using YouTube API."""
    youtube = get_youtube()
    if not youtube:
        print(f"  WARNING: Cannot schedule - no YouTube API client")
        return False
    try:
        youtube.videos().update(
            part="status",
            body={
                "id": video_id,
                "status": {
                    "privacyStatus": "private",
                    "publishAt": publish_at,
                },
            },
        ).execute()
        print(f"  Scheduled: {publish_at}")
        return True
    except Exception as e:
        print(f"  WARNING: Schedule failed: {e}")
        return False


def upload_one(num, privacy, playlist_id, dry_run):
    """Upload a single episode. Returns status string."""
    lab = f"EP{num:02d}"
    ep_dir = find_episode_dir(num)
    if not ep_dir:
        return f"{lab}: NO DIR"

    video = find_outro(ep_dir)
    srt = find_srt(ep_dir)
    cover = find_cover(ep_dir, num)
    meta = metadata.get(num)

    errs = []
    if not video: errs.append("no-outro-video")
    if not srt: errs.append("no-srt")
    if not meta: errs.append("no-meta")
    if not meta or not meta.get("title"): errs.append("no-title")

    if errs:
        return f"{lab}: SKIP ({'/'.join(errs)})"

    video_name = os.path.basename(video)
    srt_name = os.path.basename(srt)
    cover_name = os.path.basename(cover) if cover else "none"

    # Determine privacy mode
    schedule_time = meta.get("schedule", "").strip()
    effective_privacy = "private" if schedule_time else privacy

    cmd = [
        UPLOADER,
        "-filename", video,
        "-title", meta["title"],
        "-description", meta["desc"],
        "-tags", meta["tags"],
        "-caption", srt,
        "-language", "zh",
        "-privacy", effective_privacy,
        "-secrets", SECRETS,
    ]
    if playlist_id:
        cmd += ["-playlistID", playlist_id]
    if cover:
        cmd += ["-thumbnail", cover]

    print(f"  video: {video_name}")
    print(f"  srt:   {srt_name}")
    print(f"  cover: {cover_name}")
    if schedule_time:
        print(f"  schedule: {schedule_time} (privacy=private)")

    if dry_run:
        print(f"  [DRY RUN]")
        return f"{lab}: DRY RUN"

    try:
        uploader_dir = os.path.dirname(UPLOADER)
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=600, cwd=uploader_dir)
        if result.returncode == 0:
            print(f"  Upload OK")
            # Extract video ID from output
            vid_match = re.search(r"Video ID:\s*(\S+)", result.stdout)
            if vid_match:
                vid = vid_match.group(1)
                print(f"  Video ID: {vid}")
                # Schedule if needed
                if schedule_time and vid:
                    schedule_video(vid, schedule_time)
            return f"{lab}: OK"
        else:
            err = (result.stderr.strip() or result.stdout.strip())[-500:]
            print(f"  FAIL: {err}")
            return f"{lab}: FAIL"
    except subprocess.TimeoutExpired:
        return f"{lab}: TIMEOUT"
    except Exception as e:
        return f"{lab}: ERROR - {e}"


def main():
    parser = argparse.ArgumentParser(description="Batch upload 货币崛起 videos to YouTube")
    parser.add_argument("episodes", help="Episode numbers: 1 / 1,3,5 / 1-5 / 1,3-6,10")
    parser.add_argument("--privacy", default="unlisted", choices=["public", "unlisted", "private"])
    parser.add_argument("--playlist", default="auto", help="YouTube playlist ID (default: auto-detect '货币崛起')")
    parser.add_argument("--dry-run", action="store_true", help="Only print what would be done")
    args = parser.parse_args()

    global metadata
    metadata = load_metadata()
    if not metadata:
        print("WARNING: No metadata loaded from upload-meta.md")

    # Resolve playlist ID
    playlist_id = args.playlist
    if playlist_id == "auto":
        playlist_id = get_playlist_id()
        if not playlist_id:
            print("WARNING: Could not auto-detect playlist, proceeding without playlist")
    elif playlist_id.lower() == "none" or playlist_id == "":
        playlist_id = ""

    ep_nums = parse_episodes(args.episodes)
    if not ep_nums:
        print("ERROR: No valid episode numbers specified")
        sys.exit(1)

    print("=" * 50)
    print(f"  Batch Upload - {len(ep_nums)} episodes")
    if args.dry_run:
        print("  *** DRY RUN ***")
    if args.playlist:
        print(f"  playlist: {args.playlist}")
    print("=" * 50)

    results = []
    for i, n in enumerate(ep_nums, 1):
        lab = f"EP{n:02d}"
        print(f"\n[{i}/{len(ep_nums)}] {lab} ...")
        r = upload_one(n, args.privacy, playlist_id, args.dry_run)
        results.append(r)

    print("\n" + "=" * 50)
    print("  Summary")
    print("=" * 50)
    for r in results:
        print(f"  {r}")

    # Also save result log
    log_path = os.path.join(ROOT, "upload-log.json")
    log = {
        "episodes": ep_nums,
        "privacy": args.privacy,
        "playlist": args.playlist,
        "results": results,
    }
    with open(log_path, "w", encoding="utf-8") as f:
        json.dump(log, f, ensure_ascii=False, indent=2)
    print(f"\nLog saved to: {log_path}")


if __name__ == "__main__":
    main()
