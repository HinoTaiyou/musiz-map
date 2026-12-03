"""地図と、その下の検索・履歴・曲のタブ。"""

from __future__ import annotations

import html

import streamlit as st

from musiz_map import (
    DEFAULT_CENTER,
    DEFAULT_ZOOM,
    KIND_COLOR,
    PlaceLookupError,
    build_deck,
    listen_pins,
    remember_place,
    search_place,
    selected_pin,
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
        [data-testid="stDeckGlJsonChart"] { border: 1px solid #e3ebf3; border-radius: 24px; overflow: hidden; }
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
    st.session_state.map_zoom = 14.0
    st.session_state.map_search = place


def _map_page() -> None:
    st.markdown("<p class='section-title'>マップ</p>", unsafe_allow_html=True)
    dots = "".join(
        f"<span><i class='map-dot' style='background:rgb({rgb[0]},{rgb[1]},{rgb[2]})'></i>{html.escape(kind)}</span>"
        for kind, rgb in KIND_COLOR.items()
    )
    st.markdown(f"<div class='map-legend'>{dots}</div>", unsafe_allow_html=True)
    places = _places()
    center = st.session_state.get("map_center") or DEFAULT_CENTER
    zoom = float(st.session_state.get("map_zoom") or DEFAULT_ZOOM)
    focus = st.session_state.get("map_search")
    here = _here()
    view_key = f"{center[0]:.4f}-{center[1]:.4f}-{zoom:.0f}-{len(places)}"
    chart = st.pydeck_chart(
        build_deck(center, zoom, focus, here, places),
        on_select="rerun",
        selection_mode="single-object",
        height=420,
        key=f"musiz-map-{view_key}",
    )
    objects = getattr(getattr(chart, "selection", None), "objects", {}) or {}
    picked = selected_pin(objects)
    favorite_hit = (objects.get("favorites") or [None])[0]
    if picked is not None:
        st.caption(f"{picked['name']} · {picked['song']} / {picked['artist']}")
    elif favorite_hit:
        st.caption(f"{favorite_hit.get('name', 'お気に入り')} · お気に入り")
    elif focus is not None:
        st.caption(f"{focus['name']} · 検索した場所")

    search_tab, history_tab, song_tab = st.tabs(["検索", "履歴・お気に入り", "この場所の曲"])
    with search_tab:
        st.caption("現在地以外の場所を探すと、地図にピンが付きます。")
        with st.form("place_search"):
            query = st.text_input("場所", placeholder="豊洲、清澄白河、高尾山", label_visibility="collapsed")
            submitted = st.form_submit_button("検索", type="primary")
        if st.button("現在地に戻る", key="map_here"):
            st.session_state.map_search = None
            if here is None:
                st.session_state.ask_here = True
            else:
                st.session_state.map_center = here
                st.session_state.map_zoom = 14.0
                st.rerun()
        if st.session_state.get("ask_here") and here is None:
            st.caption("ブラウザの位置情報を確認しています。")
            _ask_location()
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
            st.caption("検索した場所がここに残ります。")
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
        if picked is not None:
            songs = [picked] + [pin for pin in songs if pin["name"] != picked["name"]]
        for pin in songs:
            st.markdown(
                f"**{html.escape(pin['name'])}** · {html.escape(pin['kind'])}  \n{html.escape(pin['song'])} / {html.escape(pin['artist'])}"
            )


def _ask_location() -> None:
    st.html(
        """
        <script>
        (() => {
          if (window.__musizLoc || !navigator.geolocation) return;
          window.__musizLoc = true;
          navigator.geolocation.getCurrentPosition((pos) => {
            const url = new URL(window.location.href);
            url.searchParams.set("lat", String(pos.coords.latitude));
            url.searchParams.set("lon", String(pos.coords.longitude));
            window.location.replace(url.toString());
          });
        })();
        </script>
        """,
        unsafe_allow_javascript=True,
    )


if __name__ == "__main__":
    main()
