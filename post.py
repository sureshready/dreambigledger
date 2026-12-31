#!/usr/bin/env python3
"""Post the next folder in queue/ to Instagram as a carousel.

  python post.py check   only test the token and account (posts nothing)
  python post.py         post the next folder, then move it to posted/
"""
import json, os, sys, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
API = "https://graph.facebook.com/" + os.getenv("GRAPH_VERSION", "v26.0")


def call(method, path, **params):
    params["access_token"] = os.environ["IG_ACCESS_TOKEN"].strip()
    data = urllib.parse.urlencode(params)
    url = f"{API}/{path}"
    if method == "GET":
        req = urllib.request.Request(f"{url}?{data}")
    else:
        req = urllib.request.Request(url, data=data.encode())
    try:
        with urllib.request.urlopen(req, timeout=60) as res:
            return json.load(res)
    except urllib.error.HTTPError as e:
        # Never print the request: it holds the token.
        sys.exit(f"Instagram error {e.code} on {path}: {e.read().decode(errors='replace')}")


def wait(container):
    for _ in range(30):
        status = call("GET", container, fields="status_code,status")
        if status.get("status_code") == "FINISHED":
            return
        if status.get("status_code") in ("ERROR", "EXPIRED"):
            sys.exit(f"Upload failed: {status}")
        time.sleep(10)
    sys.exit("Instagram took too long to process the upload")


def main():
    ig = os.environ["IG_USER_ID"].strip()
    if sys.argv[1:] == ["check"]:
        print("Connected to:", call("GET", ig, fields="username")["username"])
        return
    queue = sorted(p for p in (ROOT / "queue").glob("*") if p.is_dir())
    if not queue:
        print("Queue is empty, nothing to post")
        return
    folder = queue[0]
    images = sorted(folder.glob("*.jpg"))
    caption = (folder / "caption.txt").read_text(encoding="utf-8").strip()
    if not 2 <= len(images) <= 10 or not caption:
        sys.exit(f"{folder.name}: needs 2 to 10 jpg files and a caption")

    # Skip anything already on the account, so a re-run cannot post twice.
    recent = call("GET", f"{ig}/media", fields="caption", limit=25).get("data", [])
    if any((m.get("caption") or "").strip() == caption for m in recent):
        print("Already posted:", folder.name)
    else:
        base = (f"https://raw.githubusercontent.com/{os.environ['GITHUB_REPOSITORY']}/"
                f"{os.environ['GITHUB_SHA']}/queue/{urllib.parse.quote(folder.name)}/")
        children = []
        for image in images:
            item = call("POST", f"{ig}/media", is_carousel_item="true",
                        image_url=base + urllib.parse.quote(image.name))["id"]
            wait(item)
            children.append(item)
        post = call("POST", f"{ig}/media", media_type="CAROUSEL",
                    children=",".join(children), caption=caption)["id"]
        wait(post)
        call("POST", f"{ig}/media_publish", creation_id=post)
        print("Posted:", folder.name)

    (ROOT / "posted").mkdir(exist_ok=True)
    folder.rename(ROOT / "posted" / folder.name)


if __name__ == "__main__":
    main()
