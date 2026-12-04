"""画面。起動は streamlit run app.py。"""

from __future__ import annotations

import html

import streamlit as st

from map.view import label_map
from places import (
    DEFAULT_CENTER,
    DEFAULT_ZOOM,
    PlaceLookupError,
    listen_pins,
    place_from_label,
    remember_place,
    search_place,
    set_favorite,
)


def main() -> None:
    st.set_page_config(page_title="musiz-map", layout="centered", initial_sidebar_state="collapsed")
    _styles()
    st.markdown("<div class='topbar'><p class='mark'>musiz-map</p></div>", unsafe_allow_html=True)
    _map_page()


def _styles() -> None:
    st.markdown(
        """
        <style>
        html, body, .stApp {
            font-family: "Hiragino Sans", "Hiragino Kaku Gothic ProN", "Avenir Next", "Segoe UI", sans-serif;
            background: linear-gradient(180deg, #c5e4f7 0px, #f4f8fc 240px, #f4f8fc 100%);
            color: #1c2833;
        }
        header[data-testid="stHeader"], footer, [data-testid="stToolbar"], #MainMenu { display: none !important; }
        .block-container { max-width: 760px; padding-top: 1.2rem; }
        .stMarkdown .mark { margin: 0 0 0.8rem; color: #1b7fbf; font-size: 1.15rem; font-weight: 700; }
        .stMarkdown .section-title { margin: 0 0 0.6rem; color: #16324a; font-size: 1.2rem; font-weight: 700; }
        iframe {
            border: 1px solid #e3ebf3; border-radius: 24px;
        }
        .stMarkdown .map-legend { display: flex; flex-wrap: wrap; gap: 0.45rem 0.85rem; margin: 0.35rem 0 0.2rem; }
        .stMarkdown .map-legend span { color: #5c6b7a; font-size: 0.82rem; font-weight: 700; }
        .stMarkdown .map-dot {
            display: inline-block; width: 0.55rem; height: 0.55rem; border-radius: 999px;
            margin-right: 0.28rem; vertical-align: 1px;
        }
        .stButton > button {
            border-radius: 12px; min-height: 2.6rem; font-weight: 700; border: 0;
            background: #1b3a5c; color: #ffffff;
        }
        .stMarkdown .place-card {
            margin: 0.75rem 0 0.2rem; padding: 0.9rem 1rem; background: #ffffff;
            border-radius: 18px; box-shadow: 0 8px 24px rgba(22, 50, 74, 0.08);
        }
        .stMarkdown .place-name { margin: 0; color: #16324a; font-size: 1.15rem; font-weight: 700; }
        .stMarkdown .place-meta { margin: 0.25rem 0 0; color: #5c6b7a; font-size: 0.85rem; font-weight: 700; }
        .stMarkdown .place-kicker { margin: 0.7rem 0 0; color: #1b7fbf; font-size: 0.75rem; font-weight: 700; }
        .stMarkdown .place-song { margin: 0.15rem 0 0; color: #16324a; font-weight: 700; }
        </style>
        """,
        unsafe_allow_html=True,
    )


def _places() -> list:
    places = st.session_state.get("map_history")
    return list(places) if isinstance(places, list) else []


def _here() -> tuple[float, float] | None:
    try:
        lat = float(st.query_params.get("lat"))
        lon = float(st.query_params.get("lon"))
    except (TypeError, ValueError):
        return None
    if -90 <= lat <= 90 and -180 <= lon <= 180:
        return lat, lon
    return None


def _focus(place) -> None:
    st.session_state.map_center = (float(place["lat"]), float(place["lon"]))
    st.session_state.map_zoom = 16.0
    st.session_state.map_search = place
    st.session_state.map_move = int(st.session_state.get("map_move") or 0) + 1


def _return_here(here: tuple[float, float]) -> None:
    st.session_state.map_center = here
    st.session_state.map_zoom = 16.0
    st.session_state.map_move = int(st.session_state.get("map_move") or 0) + 1
    st.session_state.loc_denied = False


def _take_location_from_url(here: tuple[float, float] | None) -> None:
    if st.query_params.get("loc") == "denied":
        st.session_state.ask_here = False
        st.session_state.loc_denied = True
        st.query_params.pop("loc", None)
    if st.query_params.get("goto") == "1" and here:
        st.session_state.ask_here = False
        _return_here(here)
        st.query_params.pop("goto", None)


def _map_page() -> None:
    st.markdown("<p class='section-title'>マップ</p>", unsafe_allow_html=True)
    places = _places()
    focus = st.session_state.get("map_search")
    here = _here()
    _take_location_from_url(here)
    center = st.session_state.get("map_center") or DEFAULT_CENTER
    zoom = int(st.session_state.get("map_zoom") or DEFAULT_ZOOM)
    st.caption("地図に書いてある名前を押すと、その場所が出ます。")
    pin = None
    if focus and focus.get("lat") is not None and focus.get("lon") is not None:
        pin = {"name": focus.get("name") or "", "lat": float(focus["lat"]), "lon": float(focus["lon"])}
    stars = [
        {"name": place.get("name") or "", "lat": float(place["lat"]), "lon": float(place["lon"])}
        for place in places
        if place.get("favorite")
    ]
    picked = label_map(
        lat=float(center[0]),
        lon=float(center[1]),
        zoom=zoom,
        move=int(st.session_state.get("map_move") or 0),
        pin=pin,
        favorites=stars,
        here={"lat": here[0], "lon": here[1]} if here else None,
    )
    if isinstance(picked, dict) and picked.get("id") != st.session_state.get("label_click_id"):
        place = place_from_label(picked)
        if place is not None:
            st.session_state.label_click_id = picked.get("id")
            st.session_state.map_search = place
            st.session_state.map_history = remember_place(places, place)
            st.rerun()
    if here is not None:
        st.caption("青い点が現在地です。")
    elif st.session_state.get("loc_denied"):
        st.caption("位置情報をオンにすると、現在地が表示されます。右下のボタンをもう一度押してください。")
    if focus and focus.get("name"):
        _show_place(focus)

    search_tab, history_tab, song_tab = st.tabs(["検索", "履歴・お気に入り", "この場所の曲"])
    with search_tab:
        st.caption("地名で探すと、そこにピンが付きます。")
        with st.form("place_search"):
            query = st.text_input("場所", placeholder="豊洲、清澄白河、高尾山", label_visibility="collapsed")
            submitted = st.form_submit_button("検索", type="primary")
        if submitted and query.strip():
            try:
                found = search_place(query)
            except PlaceLookupError:
                st.info("場所を確認できませんでした。しばらくしてからもう一度検索してください。")
            else:
                if found is None:
                    st.info("その場所は見つかりませんでした。")
                else:
                    _focus(found)
                    st.session_state.map_history = remember_place(places, found)
                    st.rerun()
    with history_tab:
        if not places:
            st.caption("押した場所や検索した場所がここに残ります。")
        for index, place in enumerate(places):
            label = "お気に入りを外す" if place.get("favorite") else "お気に入り"
            mark = "★ " if place.get("favorite") else ""
            jump, save = st.columns([3, 2])
            with jump:
                if st.button(f"{mark}{place['name']}", key=f"map_go_{index}", width="stretch"):
                    _focus(place)
                    st.rerun()
            with save:
                if st.button(label, key=f"map_fav_{index}", width="stretch"):
                    st.session_state.map_history = set_favorite(places, place, not place.get("favorite"))
                    st.rerun()
    with song_tab:
        songs = listen_pins()
        if focus and focus.get("song"):
            songs = [focus] + [pin for pin in songs if pin["name"] != focus["name"]]
        for pin in songs:
            st.markdown(
                f"**{html.escape(pin['name'])}** · {html.escape(pin['kind'])}  \n{html.escape(pin['song'])} / {html.escape(pin['artist'])}"
            )


def _show_place(place) -> None:
    if not place:
        return
    detail = str(place.get("detail") or place.get("kind") or "")
    address = str(place.get("address") or "")
    meta = " · ".join(part for part in (detail, address) if part)
    song = str(place.get("song") or "")
    artist = str(place.get("artist") or "")
    song_line = f"{html.escape(song)} / {html.escape(artist)}" if song and artist else ""
    st.markdown(
        "<div class='place-card'>"
        f"<p class='place-name'>{html.escape(str(place.get('name') or ''))}</p>"
        + (f"<p class='place-meta'>{html.escape(meta)}</p>" if meta else "")
        + (f"<p class='place-kicker'>この場所の曲</p><p class='place-song'>{song_line}</p>" if song_line else "")
        + "</div>",
        unsafe_allow_html=True,
    )
    preview = place.get("preview")
    if preview:
        st.audio(preview)


if __name__ == "__main__":
    main()
