"""聴取ピンと、地名から地図の中心を決める。"""

from __future__ import annotations

from typing import Any

import pydeck as pdk
import requests

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
USER_AGENT = "musiz-map/0.1"
DEFAULT_CENTER = (35.665, 139.795)
DEFAULT_ZOOM = 12.0

KIND_COLOR = {
    "海辺": [27, 127, 191],
    "街": [22, 50, 74],
    "駅": [92, 107, 122],
    "公園": [47, 133, 90],
    "山": [138, 90, 47],
}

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


def build_deck(
    center: tuple[float, float],
    zoom: float,
    search_pin: dict[str, Any] | None,
    here: tuple[float, float] | None,
    places: list[dict[str, Any]] | None = None,
) -> pdk.Deck:
    layers = [
        pdk.Layer(
            "ScatterplotLayer",
            id="listens",
            data=listen_pins(),
            get_position="[lon, lat]",
            get_fill_color="color",
            get_radius=160,
            radius_min_pixels=8,
            radius_max_pixels=28,
            pickable=True,
            auto_highlight=True,
        )
    ]
    favorites = [place for place in (places or []) if place.get("favorite")]
    if favorites:
        layers.append(
            pdk.Layer(
                "ScatterplotLayer",
                id="favorites",
                data=[{**place, "kind": "お気に入り", "song": "", "artist": "", "line": "お気に入り"} for place in favorites],
                get_position="[lon, lat]",
                get_fill_color=[27, 127, 191, 230],
                get_radius=150,
                radius_min_pixels=8,
                radius_max_pixels=26,
                pickable=True,
                auto_highlight=True,
            )
        )
    if search_pin is not None:
        layers.append(
            pdk.Layer(
                "ScatterplotLayer",
                id="search",
                data=[{**search_pin, "kind": "検索した場所", "song": "", "artist": "", "line": "検索した場所"}],
                get_position="[lon, lat]",
                get_fill_color=[212, 83, 58, 230],
                get_line_color=[255, 255, 255, 255],
                get_radius=180,
                radius_min_pixels=10,
                radius_max_pixels=32,
                stroked=True,
                line_width_min_pixels=2,
                pickable=True,
            )
        )
    if here is not None:
        layers.append(
            pdk.Layer(
                "ScatterplotLayer",
                id="here",
                data=[{"lat": here[0], "lon": here[1], "name": "現在地", "kind": "", "song": "", "artist": "", "line": "現在地"}],
                get_position="[lon, lat]",
                get_fill_color=[255, 255, 255, 230],
                get_line_color=[27, 127, 191, 255],
                get_radius=90,
                radius_min_pixels=8,
                radius_max_pixels=22,
                stroked=True,
                line_width_min_pixels=3,
                pickable=False,
            )
        )
    return pdk.Deck(
        map_style="https://basemaps.cartocdn.com/gl/positron-gl-style/style.json",
        initial_view_state=pdk.ViewState(latitude=center[0], longitude=center[1], zoom=zoom, controller=True),
        layers=layers,
        tooltip={
            "html": "<b>{name}</b><br/>{kind}<br/>{line}",
            "style": {"color": "#16324a", "backgroundColor": "#ffffff", "fontSize": "0.85rem"},
        },
    )
