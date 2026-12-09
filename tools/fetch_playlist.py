#!/usr/bin/env python3
"""Збирає повний список треків плейлиста YouTube / YouTube Music
(ID, назва, тривалість) у JSON для сайту. Працює через офіційний
YouTube Data API v3, потрібен API-ключ (див. README).

    YT_API_KEY=ключ python3 tools/fetch_playlist.py <ID або посилання> playlists/<назва>.json

Пропускає треки, які не можна вбудовувати на сайти, приватні, видалені
та заблоковані в країні COUNTRY (за замовчуванням UA).
"""
import json, os, re, sys, urllib.parse, urllib.request

API = "https://www.googleapis.com/youtube/v3/"
KEY = os.environ.get("YT_API_KEY", "")
COUNTRY = os.environ.get("COUNTRY", "UA")  # треки, заблоковані в цій країні, пропускаються


def call(method, **params):
    url = API + method + "?" + urllib.parse.urlencode(params)
    headers = {"X-Goog-Api-Key": KEY} if KEY else {}
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as r:
        return json.load(r)


def seconds(iso):  # PT1H2M3S -> 3723
    m = re.fullmatch(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso or "")
    if not m:
        return 0
    d, h, mi, s = (int(x or 0) for x in m.groups())
    return ((d * 24 + h) * 60 + mi) * 60 + s


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    src, out = sys.argv[1], sys.argv[2]
    m = re.search(r"list=([\w-]+)", src)
    pid = m.group(1) if m else src

    ids, token = [], None
    while True:
        page = call("playlistItems", part="contentDetails", playlistId=pid, maxResults=50,
                    **({"pageToken": token} if token else {}))
        ids += [it["contentDetails"]["videoId"] for it in page.get("items", [])]
        token = page.get("nextPageToken")
        if not token:
            break

    tracks, skipped = [], 0
    for i in range(0, len(ids), 50):
        info = call("videos", part="snippet,contentDetails,status", id=",".join(ids[i:i + 50]))
        by_id = {v["id"]: v for v in info.get("items", [])}
        for vid in ids[i:i + 50]:
            v = by_id.get(vid)
            if not v or not v["status"].get("embeddable") or v["status"].get("privacyStatus") == "private":
                skipped += 1
                continue
            rr = v["contentDetails"].get("regionRestriction", {})
            if COUNTRY in rr.get("blocked", []) or ("allowed" in rr and COUNTRY not in rr["allowed"]):
                skipped += 1
                continue
            dur = seconds(v["contentDetails"].get("duration"))
            if dur:
                artist = re.sub(r" - Topic$", "", v["snippet"].get("channelTitle", ""))
                tracks.append({"id": vid, "title": v["snippet"]["title"], "artist": artist, "dur": dur})

    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        json.dump({"playlist": pid, "tracks": tracks}, f, ensure_ascii=False, indent=0)
    total = sum(t["dur"] for t in tracks)
    print(f"У плейлисті {len(ids)}, у файл записано {len(tracks)} "
          f"({total // 3600} год {total % 3600 // 60} хв), пропущено {skipped} -> {out}")


main()
