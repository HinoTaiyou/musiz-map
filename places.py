"""場所の名前、検索、履歴。画面の見た目は app.py、地図は map/。"""

from __future__ import annotations

import time
from typing import Any

import requests

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
REVERSE_URL = "https://nominatim.openstreetmap.org/reverse"
# 押した地点の公園名などは Photon。キー不要で、公園の中を押しても公園名が返る。
PHOTON_URL = "https://photon.komoot.io/reverse"
USER_AGENT = "musiz-map/0.1"
DEFAULT_CENTER = (35.665, 139.795)
DEFAULT_ZOOM = 15.0
ITUNES_URL = "https://itunes.apple.com/search"
# 1秒に1回まで、という Nominatim の条件に合わせる。
_NOMINATIM_GAP = 1.05
_PLACE_QUERIES = (
    ("q", "海浜", "海", "海辺", 6),
    ("q", "公園", "公園", "公園", 8),
    ("q", "山", "山", "山", 4),
    ("q", "神社", "観光", "観光", 5),
    ("q", "庭園", "観光", "観光", 4),
)
_SKIP_NAMES = {"公開空地", "屋上庭園", "花菖蒲", "資料館"}

KIND_COLOR = {
    "海辺": [27, 127, 191],
    "街": [22, 50, 74],
    "駅": [92, 107, 122],
    "公園": [47, 133, 90],
    "山": [138, 90, 47],
    "観光": [168, 78, 122],
}
MAP_LEGEND = (
    ("海", "海辺"),
    ("公園", "公園"),
    ("山", "山"),
    ("観光", "観光"),
)

# 地図を空にしないための見本。実際の再生記録ではない。
SAMPLE_PINS = (
    {"name": "豊洲", "kind": "海辺", "song": "海を見ていた午後", "artist": "荒井由実", "lat": 35.6545, "lon": 139.7964},
    {"name": "清澄白河", "kind": "街", "song": "色彩都市", "artist": "大貫妙子", "lat": 35.6820, "lon": 139.7983},
    {"name": "門前仲町", "kind": "駅", "song": "SPARKLE", "artist": "山下達郎", "lat": 35.6724, "lon": 139.7958},
    {"name": "木場公園", "kind": "公園", "song": "君は天然色", "artist": "大滝詠一", "lat": 35.6748, "lon": 139.8068},
    {"name": "お台場海浜公園", "kind": "海辺", "song": "September", "artist": "竹内まりや", "lat": 35.6298, "lon": 139.7756},
    {"name": "高尾山", "kind": "山", "song": "ばらの花", "artist": "くるり", "lat": 35.6251, "lon": 139.2434},
)


def listen_pins() -> list[dict[str, Any]]:
    pins = []
    for pin in SAMPLE_PINS:
        color = KIND_COLOR.get(pin["kind"], [27, 127, 191])
        pins.append({**pin, "color": color, "line": f"{pin['song']} / {pin['artist']}"})
    return pins


def place_from_nominatim(rows: list[dict[str, Any]], fallback: str) -> dict[str, Any] | None:
    if not rows:
        return None
    row = rows[0]
    name = str(row.get("name") or "").strip() or fallback.strip()
    try:
        lat = float(row["lat"])
        lon = float(row["lon"])
    except (KeyError, TypeError, ValueError):
        return None
    if not name or not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None
    return {"name": name, "lat": lat, "lon": lon}


class PlaceLookupError(Exception):
    """地名検索が通信か応答で失敗した。見つからない場合は None で、この例外にはしない。"""


def search_place(query: str, timeout: float = 10) -> dict[str, Any] | None:
    text = query.strip()
    if not text:
        return None
    try:
        response = requests.get(
            NOMINATIM_URL,
            params={
                "q": text,
                "format": "jsonv2",
                "limit": 1,
                "countrycodes": "jp",
                "accept-language": "ja",
            },
            headers={"User-Agent": USER_AGENT},
            timeout=timeout,
        )
        response.raise_for_status()
        rows = response.json()
    except (requests.RequestException, ValueError) as exc:
        raise PlaceLookupError("場所を確認できませんでした。") from exc
    if not isinstance(rows, list):
        raise PlaceLookupError("場所を確認できませんでした。")
    return place_from_nominatim(rows, text)


def place_from_reverse(payload: dict[str, Any] | None, lat: float, lon: float) -> dict[str, Any] | None:
    """逆ジオコードの応答から、押した座標のまま短い地名を取る。"""
    label = _reverse_label(payload)
    if not label or not (-90 <= float(lat) <= 90 and -180 <= float(lon) <= 180):
        return None
    return {"name": label, "lat": float(lat), "lon": float(lon)}


def place_for_click(lat: float, lon: float, payload: dict[str, Any] | None) -> dict[str, Any]:
    """地名が取れなくても、押した場所にはピンを残す。"""
    place = place_from_reverse(payload, lat, lon)
    if place is not None:
        return place
    return {"name": "履歴", "lat": float(lat), "lon": float(lon)}


def _reverse_label(payload: dict[str, Any] | None) -> str:
    if not isinstance(payload, dict) or payload.get("error"):
        return ""
    address = payload.get("address") if isinstance(payload.get("address"), dict) else {}
    candidates = [
        payload.get("name"),
        address.get("amenity"),
        address.get("shop"),
        address.get("tourism"),
        address.get("leisure"),
        address.get("railway"),
        address.get("road"),
        address.get("neighbourhood"),
        address.get("quarter"),
        address.get("suburb"),
        address.get("city_district"),
        address.get("town"),
        address.get("city"),
    ]
    for item in candidates:
        text = str(item or "").strip()
        if text and not text.isdigit():
            return text
    return str(payload.get("display_name") or "").split(",")[0].strip()


_OSM_DETAIL = {
    ("leisure", "park"): "公園",
    ("leisure", "garden"): "庭園",
    ("leisure", "playground"): "公園",
    ("leisure", "nature_reserve"): "自然",
    ("natural", "peak"): "山",
    ("natural", "volcano"): "山",
    ("natural", "wood"): "森",
    ("natural", "beach"): "海",
    ("natural", "water"): "水辺",
    ("natural", "coastline"): "海",
    ("natural", "bay"): "海",
    ("waterway", "river"): "川",
    ("waterway", "canal"): "川",
    ("amenity", "place_of_worship"): "寺社",
    ("tourism", "attraction"): "観光",
    ("tourism", "museum"): "博物館",
    ("tourism", "gallery"): "美術館",
    ("tourism", "viewpoint"): "展望",
    ("tourism", "zoo"): "動物園",
    ("tourism", "aquarium"): "水族館",
    ("historic", "castle"): "城",
    ("highway", "footway"): "道",
    ("highway", "path"): "道",
    ("highway", "residential"): "道",
    ("highway", "tertiary"): "道",
    ("highway", "primary"): "道",
    ("highway", "secondary"): "道",
    ("building", "residential"): "建物",
    ("building", "yes"): "建物",
    ("building", "apartments"): "建物",
}


def osm_detail(key: str, value: str, name: str) -> str:
    """OpenStreetMap の種類を、画面に出す日本語にする。"""
    detail = _OSM_DETAIL.get((key, value), "")
    if detail:
        return detail
    if "公園" in name:
        return "公園"
    if name.endswith(("神社", "寺", "宮")):
        return "寺社"
    if "庭園" in name or "植物園" in name:
        return "庭園"
    if name.endswith("山"):
        return "山"
    if any(word in name for word in ("海浜", "海岸", "ビーチ")):
        return "海"
    return ""


_CLASS_DETAIL = {
    "park": "公園",
    "garden": "庭園",
    "playground": "公園",
    "national_park": "公園",
    "nature_reserve": "自然",
    "protected_area": "自然",
    "peak": "山",
    "volcano": "山",
    "beach": "海",
    "sea": "海",
    "ocean": "海",
    "water": "水辺",
    "lake": "水辺",
    "river": "川",
    "stream": "川",
    "canal": "川",
    "dock": "海",
    "school": "学校",
    "university": "大学",
    "college": "大学",
    "kindergarten": "学校",
    "hospital": "病院",
    "place_of_worship": "寺社",
    "museum": "博物館",
    "gallery": "美術館",
    "attraction": "観光",
    "viewpoint": "展望",
    "zoo": "動物園",
    "aquarium": "水族館",
    "castle": "城",
    "station": "駅",
    "railway": "駅",
    "rail": "駅",
    "halt": "駅",
    "subway": "駅",
    "bus": "バス停",
    "cemetery": "墓地",
    "pitch": "運動場",
    "stadium": "競技場",
    "library": "図書館",
    "cafe": "カフェ",
    "restaurant": "レストラン",
}


def label_detail(kind: str, subclass: str, layer: str, name: str) -> str:
    """地図ラベルの種類を、カードに出す日本語にする。"""
    for key in (subclass, kind):
        if key in _CLASS_DETAIL:
            return _CLASS_DETAIL[key]
    if "park" in layer:
        return "公園"
    if "peak" in layer:
        return "山"
    if layer.startswith("water"):
        return "水辺"
    if layer.startswith("highway"):
        return "道"
    return osm_detail("", kind, name)


def place_from_label(payload: dict[str, Any] | None) -> dict[str, Any] | None:
    """地図上の名前を押したときだけ場所にする。名前が無ければ何も返さない。"""
    if not isinstance(payload, dict):
        return None
    name = str(payload.get("name") or "").strip()
    try:
        lat = float(payload["lat"])
        lon = float(payload["lon"])
    except (KeyError, TypeError, ValueError):
        return None
    if not name or not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None
    place: dict[str, Any] = {"name": name, "lat": lat, "lon": lon}
    detail = label_detail(
        str(payload.get("kind") or ""),
        str(payload.get("subclass") or ""),
        str(payload.get("layer") or ""),
        name,
    )
    if detail:
        place["detail"] = detail
    return place


def place_from_photon(payload: dict[str, Any] | None, lat: float, lon: float) -> dict[str, Any]:
    """Photon の逆引きから、押した座標のまま場所名と種類を取る。"""
    lat = float(lat)
    lon = float(lon)
    blank = {"name": "履歴", "lat": lat, "lon": lon}
    features = payload.get("features") if isinstance(payload, dict) else None
    if not isinstance(features, list) or not features or not isinstance(features[0], dict):
        return blank
    props = features[0].get("properties")
    if not isinstance(props, dict):
        return blank
    name = str(props.get("name") or "").strip() or str(props.get("street") or "").strip()
    if not name:
        return blank
    place: dict[str, Any] = {"name": name, "lat": lat, "lon": lon}
    detail = osm_detail(str(props.get("osm_key") or ""), str(props.get("osm_value") or ""), name)
    if detail:
        place["detail"] = detail
    address = _photon_address(props, name)
    if address:
        place["address"] = address
    return place


def _photon_address(props: dict[str, Any], name: str) -> str:
    parts: list[str] = []
    for key in ("street", "locality", "district", "city"):
        text = str(props.get(key) or "").strip()
        if text and text != name and text != "日本" and text not in parts:
            parts.append(text)
    if len(parts) > 1 and parts[-1] in {"東京都", "東京"} and any(part.endswith(("区", "市", "町", "村")) for part in parts[:-1]):
        parts = parts[:-1]
    return " · ".join(parts[:3])


def lookup_place(lat: float, lon: float, timeout: float = 8) -> dict[str, Any]:
    """押した地点の場所を1回だけ調べる。地図を開いたときには呼ばない。"""
    try:
        response = requests.get(
            PHOTON_URL,
            params={"lat": lat, "lon": lon},
            headers={"User-Agent": USER_AGENT},
            timeout=timeout,
        )
        response.raise_for_status()
        payload = response.json()
    except (requests.RequestException, ValueError) as exc:
        raise PlaceLookupError("場所を確認できませんでした。") from exc
    return place_from_photon(payload if isinstance(payload, dict) else None, lat, lon)


def reverse_geocode(lat: float, lon: float, timeout: float = 8) -> dict[str, Any] | None:
    try:
        response = requests.get(
            REVERSE_URL,
            params={"lat": lat, "lon": lon, "format": "jsonv2", "zoom": 18, "accept-language": "ja"},
            headers={"User-Agent": USER_AGENT},
            timeout=timeout,
        )
        response.raise_for_status()
        payload = response.json()
    except (requests.RequestException, ValueError) as exc:
        raise PlaceLookupError("場所を確認できませんでした。") from exc
    if not isinstance(payload, dict):
        raise PlaceLookupError("場所を確認できませんでした。")
    return payload


def map_point(event: dict[str, Any] | None) -> tuple[float, float] | None:
    """Leaflet のクリックから、同じ地点を同じ値で比較できる座標にする。"""
    if not isinstance(event, dict):
        return None
    raw_lon = event.get("lng", event.get("lon"))
    try:
        lat = round(float(event["lat"]), 5)
        lon = round(float(raw_lon), 5)
    except (KeyError, TypeError, ValueError):
        return None
    if -90 <= lat <= 90 and -180 <= lon <= 180:
        return lat, lon
    return None


def unseen_click(previous: tuple[float, float] | None, event: dict[str, Any] | None) -> tuple[float, float] | None:
    point = map_point(event)
    if point is None or point == previous:
        return None
    return point


def song_for_kind(kind: str) -> dict[str, Any]:
    for pin in SAMPLE_PINS:
        if pin["kind"] == kind:
            return pin
    if kind == "観光":
        return SAMPLE_PINS[1]
    return SAMPLE_PINS[1]


def _matches_kind(kind: str, name: str, category: str, place_type: str) -> bool:
    """海・公園・山・観光だけを残す。店や学校は落とす。"""
    if name in _SKIP_NAMES:
        return False
    if place_type == "school" or (category == "amenity" and place_type == "school"):
        return False
    if kind == "海辺":
        return any(word in name for word in ("海", "浜", "海岸", "海浜"))
    if kind == "公園":
        return "公園" in name and place_type in {"park", "garden"}
    if kind == "山":
        return place_type in {"peak", "mountain", "volcano"} or (
            name.endswith("山") and category in {"natural", "tourism"}
        )
    if kind == "観光":
        if "公園" in name:
            return False
        return any(word in name for word in ("神社", "寺", "宮", "庭園", "植物園", "園", "森", "美術館", "博物館", "展望", "動物園", "水族館", "城"))
    return True


def short_address(display_name: str, name: str) -> str:
    """長い住所から、通りと区だけを残す。"""
    skipped = {name.strip(), "日本", "Japan"}
    kept = []
    for part in display_name.split(","):
        text = part.strip()
        if not text or text in skipped or (len(text) == 8 and text[3] == "-"):
            continue
        kept.append(text)
    street = next((part for part in kept if "通" in part or "丁目" in part), "")
    ward = next((part for part in kept if part.endswith("区") or part.endswith("市")), "")
    bits = [part for part in (street, ward) if part]
    if bits:
        return " · ".join(bits)
    return " · ".join(kept[:2])


def places_from_rows(rows: list[dict[str, Any]], detail: str, kind: str) -> list[dict[str, Any]]:
    """Nominatim の結果から、名前のある場所だけを残す。"""
    song = song_for_kind(kind)
    places = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        name = str(row.get("name") or "").strip()
        try:
            lat = float(row["lat"])
            lon = float(row["lon"])
        except (KeyError, TypeError, ValueError):
            continue
        if not name or not (-90 <= lat <= 90 and -180 <= lon <= 180):
            continue
        category = str(row.get("category") or "")
        place_type = str(row.get("type") or "")
        if category in {"boundary", "place"} and place_type in {"city", "suburb", "quarter", "neighbourhood", "state"}:
            continue
        if kind == "駅" and place_type not in {"station", "halt", "tram_stop"} and not name.endswith("駅"):
            continue
        if not _matches_kind(kind, name, category, place_type):
            continue
        places.append(
            {
                "name": name,
                "lat": lat,
                "lon": lon,
                "kind": kind,
                "detail": detail,
                "address": short_address(str(row.get("display_name") or ""), name),
                "song": song["song"],
                "artist": song["artist"],
                "preview": "",
            }
        )
    return places


def choose_places(places: list[dict[str, Any]], lat: float, lon: float, limit: int = 12) -> list[dict[str, Any]]:
    """近い順に、海・公園・山・観光が混ざるように選ぶ。"""
    unique = []
    for place in places:
        if any(_same_place(place, kept) or kept["name"] == place["name"] for kept in unique):
            continue
        unique.append(place)
    unique.sort(key=lambda place: (float(place["lat"]) - lat) ** 2 + (float(place["lon"]) - lon) ** 2)
    buckets: dict[str, list[dict[str, Any]]] = {}
    for place in unique:
        buckets.setdefault(str(place["kind"]), []).append(place)
    picked = []
    while len(picked) < limit and any(buckets.values()):
        for kind in ("海辺", "公園", "山", "観光"):
            group = buckets.get(kind) or []
            if group and len(picked) < limit:
                picked.append(group.pop(0))
    return picked


def nearest_place(places: list[dict[str, Any]], lat: float, lon: float, radius: float = 0.0012) -> dict[str, Any] | None:
    """押した位置に一番近い場所。radius はおよそ 130m。"""
    best = None
    best_distance = radius
    for place in places:
        distance = ((float(place["lat"]) - lat) ** 2 + (float(place["lon"]) - lon) ** 2) ** 0.5
        if distance <= best_distance:
            best = place
            best_distance = distance
    return best


def place_named(places: list[dict[str, Any]], label: str) -> dict[str, Any] | None:
    text = str(label or "").strip()
    if not text:
        return None
    for place in places:
        if place["name"] == text or text.startswith(str(place["name"])):
            return place
    return None


def pick_preview(results: list[dict[str, Any]], song: str, artist: str) -> str | None:
    """曲名とアーティストが両方合う試聴だけを返す。"""
    song_key = song.casefold()
    artist_key = artist.casefold()
    for item in results:
        if not isinstance(item, dict):
            continue
        preview = str(item.get("previewUrl") or "")
        track = str(item.get("trackName") or "").casefold()
        who = str(item.get("artistName") or "").casefold()
        if preview and song_key in track and artist_key in who:
            return preview
    return None


def tracks_from_itunes(results: list[dict[str, Any]], limit: int = 4) -> list[dict[str, Any]]:
    """試聴できる曲だけを、曲名とアーティストの重複なしで返す。"""
    tracks = []
    seen: set[tuple[str, str]] = set()
    for item in results:
        if not isinstance(item, dict):
            continue
        song = str(item.get("trackName") or "").strip()
        artist = str(item.get("artistName") or "").strip()
        preview = str(item.get("previewUrl") or "")
        if not song or not artist or not preview:
            continue
        key = (song.casefold(), artist.casefold())
        if key in seen:
            continue
        seen.add(key)
        tracks.append(
            {
                "song": song,
                "artist": artist,
                "preview": preview,
                "genre": str(item.get("primaryGenreName") or ""),
            }
        )
        if len(tracks) >= limit:
            break
    return tracks


def songs_for_genre(genre: str, limit: int = 4, timeout: float = 8) -> list[dict[str, Any]]:
    """ジャンル名で iTunes を探し、試聴できる曲を返す。失敗したら空。"""
    text = genre.strip()
    if not text:
        return []
    try:
        response = requests.get(
            ITUNES_URL,
            params={
                "term": text,
                "country": "JP",
                "media": "music",
                "entity": "song",
                "limit": max(limit, 8),
            },
            timeout=timeout,
        )
        response.raise_for_status()
        payload = response.json()
    except (requests.RequestException, ValueError):
        return []
    results = payload.get("results") if isinstance(payload, dict) else None
    if not isinstance(results, list):
        return []
    return tracks_from_itunes(results, limit)


def fetch_preview(song: str, artist: str, timeout: float = 8) -> str | None:
    try:
        response = requests.get(
            ITUNES_URL,
            params={"term": f"{song} {artist}", "country": "JP", "media": "music", "entity": "song", "limit": 8},
            timeout=timeout,
        )
        response.raise_for_status()
        payload = response.json()
    except (requests.RequestException, ValueError):
        return None
    results = payload.get("results") if isinstance(payload, dict) else None
    if not isinstance(results, list):
        return None
    return pick_preview(results, song, artist)


def _nominatim_search(params: dict[str, Any], timeout: float) -> list[dict[str, Any]]:
    try:
        response = requests.get(
            NOMINATIM_URL,
            params=params,
            headers={"User-Agent": USER_AGENT},
            timeout=timeout,
        )
        if response.status_code == 429:
            time.sleep(_NOMINATIM_GAP)
            response = requests.get(
                NOMINATIM_URL,
                params=params,
                headers={"User-Agent": USER_AGENT},
                timeout=timeout,
            )
        response.raise_for_status()
        rows = response.json()
    except (requests.RequestException, ValueError) as exc:
        raise PlaceLookupError("場所を確認できませんでした。") from exc
    if not isinstance(rows, list):
        raise PlaceLookupError("場所を確認できませんでした。")
    return rows


def nearby_places(lat: float, lon: float, timeout: float = 8) -> list[dict[str, Any]]:
    """今見ている範囲の海・公園・山・観光スポット。"""
    span = 0.015
    box = f"{lon - span},{lat + span},{lon + span},{lat - span}"
    found: list[dict[str, Any]] = []
    failures = 0
    for index, (key, value, detail, kind, limit) in enumerate(_PLACE_QUERIES):
        if index:
            time.sleep(_NOMINATIM_GAP)
        try:
            rows = _nominatim_search(
                {
                    key: value,
                    "format": "jsonv2",
                    "limit": limit,
                    "viewbox": box,
                    "bounded": 1,
                    "accept-language": "ja",
                    "countrycodes": "jp",
                },
                timeout,
            )
        except PlaceLookupError:
            failures += 1
            continue
        found.extend(places_from_rows(rows, detail, kind))
    if failures == len(_PLACE_QUERIES):
        raise PlaceLookupError("場所を確認できませんでした。")
    picked = choose_places(found, lat, lon)
    seen: set[tuple[str, str]] = set()
    for place in picked:
        key = (str(place["song"]), str(place["artist"]))
        if key not in seen:
            seen.add(key)
            preview = fetch_preview(key[0], key[1], timeout)
            for item in picked:
                if (item["song"], item["artist"]) == key:
                    item["preview"] = preview or ""
    return picked


def nearest_listen(lat: float, lon: float, radius: float = 0.002) -> dict[str, Any] | None:
    """押した位置が曲の点に近ければ、その曲を返す。radius はおよそ 200m。"""
    best = None
    best_distance = radius
    for pin in listen_pins():
        distance = ((float(pin["lat"]) - lat) ** 2 + (float(pin["lon"]) - lon) ** 2) ** 0.5
        if distance <= best_distance:
            best = pin
            best_distance = distance
    return best


def selected_pin(objects: dict[str, list[dict[str, Any]]]) -> dict[str, Any] | None:
    for item in objects.get("listens") or []:
        if item.get("song"):
            return item
    return None


def remember_place(places: list[dict[str, Any]], place: dict[str, Any]) -> list[dict[str, Any]]:
    """同じ地点は先頭に戻し、すでにお気に入りならその印を残す。"""
    favorite = False
    kept = []
    for item in places:
        if _same_place(item, place):
            favorite = bool(item.get("favorite"))
            continue
        kept.append(item)
    kept.insert(0, {**place, "favorite": favorite or bool(place.get("favorite"))})
    return kept[:20]


def set_favorite(places: list[dict[str, Any]], place: dict[str, Any], favorite: bool) -> list[dict[str, Any]]:
    updated = []
    for item in places:
        if _same_place(item, place):
            updated.append({**item, "favorite": favorite})
        else:
            updated.append(item)
    return updated


def _same_place(left: dict[str, Any], right: dict[str, Any]) -> bool:
    try:
        return abs(float(left["lat"]) - float(right["lat"])) < 0.0001 and abs(float(left["lon"]) - float(right["lon"])) < 0.0001
    except (KeyError, TypeError, ValueError):
        return False


def build_map(center: tuple[float, float], zoom: float):
    """曲の点だけを描く。押したピンは別に足して、地図の位置が戻らないようにする。"""
    import folium

    canvas = folium.Map(
        location=[float(center[0]), float(center[1])],
        zoom_start=int(zoom),
        tiles="https://tile.openstreetmap.org/{z}/{x}/{y}.png",
        attr="© OpenStreetMap contributors",
        zoom_control=True,
    )
    canvas.get_root().header.add_child(
        folium.Element(
            """
            <style>
            .place-label {
                background: rgba(255,255,255,.94);
                border: none;
                box-shadow: 0 1px 4px rgba(22,50,74,.25);
                color: #16324a;
                font-weight: 700;
                font-size: 12px;
                padding: 2px 6px;
                border-radius: 8px;
            }
            .place-label::before { display: none; }
            </style>
            """
        )
    )
    return canvas


def _label_place():
    from folium.utilities import JsCode

    return JsCode(
        """
        function(feature, layer) {
          var name = (feature.properties && feature.properties.name) || '';
          if (name) {
            layer.bindTooltip(name, {permanent: true, direction: 'top', offset: [0, -10], className: 'place-label', sticky: false});
          }
        }
        """
    )


def _dropped_pin(place: dict[str, Any]):
    """画像を読み込まなくても見えるピン。押した場所にこれを出す。"""
    import folium

    name = str(place.get("name") or "履歴")
    icon = folium.DivIcon(
        icon_size=(28, 28),
        icon_anchor=(14, 26),
        html=(
            "<div style='width:22px;height:22px;background:#d64545;border:3px solid #ffffff;"
            "border-radius:50% 50% 50% 0;transform:rotate(-45deg);"
            "box-shadow:0 2px 6px rgba(22,50,74,.35);'></div>"
        ),
    )
    return folium.Marker(
        location=[float(place["lat"]), float(place["lon"])],
        tooltip=name,
        icon=icon,
    )


def _named_layer(places: list[dict[str, Any]]):
    import folium

    features = []
    for index, place in enumerate(places):
        red, green, blue = KIND_COLOR.get(str(place.get("kind")), [22, 50, 74])
        features.append(
            {
                "type": "Feature",
                "id": index,
                "geometry": {"type": "Point", "coordinates": [float(place["lon"]), float(place["lat"])]},
                "properties": {
                    "name": str(place.get("name") or ""),
                    "preview": str(place.get("preview") or ""),
                    "fillColor": f"#{red:02x}{green:02x}{blue:02x}",
                },
            }
        )
    return folium.GeoJson(
        {"type": "FeatureCollection", "features": features},
        name="named-places",
        marker=folium.CircleMarker(radius=8, weight=2, color="#ffffff", fill=True, fill_opacity=1),
        style_function=lambda feature: {
            "fillColor": feature["properties"]["fillColor"],
            "color": "#ffffff",
            "weight": 2,
            "fillOpacity": 1,
            "radius": 8,
        },
        on_each_feature=_label_place(),
        control=False,
        show=True,
    )


def pin_layer(
    search_pin: dict[str, Any] | None,
    here: tuple[float, float] | None,
    places: list[dict[str, Any]] | None = None,
    named: list[dict[str, Any]] | None = None,
):
    """場所の名前、押したピン、お気に入り、現在地。地図本体とは別に足す。"""
    import folium

    group = folium.FeatureGroup(name="pins")
    added = False
    if named:
        _named_layer(named).add_to(group)
        added = True
    for place in places or []:
        if not place.get("favorite") or (search_pin is not None and _same_place(place, search_pin)):
            continue
        folium.CircleMarker(
            location=[float(place["lat"]), float(place["lon"])],
            radius=8,
            color="#ffffff",
            weight=2,
            fill=True,
            fill_color="#1b7fbf",
            fill_opacity=1,
            tooltip=str(place.get("name") or "お気に入り"),
        ).add_to(group)
        added = True
    if here is not None:
        folium.CircleMarker(
            location=[float(here[0]), float(here[1])],
            radius=7,
            color="#1b7fbf",
            weight=3,
            fill=True,
            fill_color="#ffffff",
            fill_opacity=1,
            tooltip="現在地",
        ).add_to(group)
        added = True
    if search_pin is not None:
        _dropped_pin(search_pin).add_to(group)
        added = True
    if not added:
        return None
    return group
