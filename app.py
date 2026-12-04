"""画面。起動は streamlit run app.py。"""

from __future__ import annotations

import html

import streamlit as st

from map.view import label_map
from places import (
    DEFAULT_CENTER,
    DEFAULT_ZOOM,
    place_from_label,
    remember_place,
)


def main() -> None:
    st.set_page_config(page_title="music-map", layout="centered", initial_sidebar_state="collapsed")
    _styles()
    st.markdown("<div class='topbar'><p class='mark'>music-map</p></div>", unsafe_allow_html=True)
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
        .block-container { max-width: 760px; padding-top: 1.2rem; padding-bottom: 6.4rem; }
        .stMarkdown .mark { margin: 0 0 0.8rem; color: #1b7fbf; font-size: 1.15rem; font-weight: 700; }
        .stMarkdown .section-title { margin: 0 0 0.6rem; color: #16324a; font-size: 1.2rem; font-weight: 700; }
        iframe {
            border: 1px solid #e3ebf3; border-radius: 24px;
            height: calc(100vh - 11.5rem) !important;
            min-height: 280px;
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
        .st-key-dock {
            position: fixed;
            z-index: 1000;
            left: 0;
            right: 0;
            bottom: 0;
            width: min(760px, 100%);
            margin: 0 auto;
            background: rgba(255, 255, 255, 0.98);
            border-top: 1px solid #e6edf3;
            box-shadow: 0 -8px 24px rgba(22, 50, 74, 0.06);
            padding: 0.15rem 0.85rem calc(0.2rem + env(safe-area-inset-bottom));
        }
        .st-key-dock button {
            display: flex !important;
            flex-direction: column !important;
            align-items: center !important;
            justify-content: center !important;
            gap: 0.12rem;
            min-height: 3.35rem;
            padding: 0.28rem 0.15rem 0.32rem !important;
            border: 0 !important;
            border-radius: 14px !important;
            background: transparent !important;
            color: #8b98a5 !important;
            box-shadow: none !important;
        }
        .st-key-dock button p {
            margin: 0; font-size: 0.62rem; font-weight: 700; line-height: 1.15;
            white-space: normal; text-align: center;
        }
        .st-key-dock button::before {
            content: "";
            display: block;
            width: 1.45rem;
            height: 1.45rem;
            background: currentColor;
            -webkit-mask: var(--dock-icon) center / contain no-repeat;
            mask: var(--dock-icon) center / contain no-repeat;
        }
        .st-key-dock_search { --dock-icon: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'%3E%3Ccircle cx='10.5' cy='10.5' r='6.2' fill='none' stroke='black' stroke-width='2.4'/%3E%3Cpath d='M15.2 15.2L20 20' fill='none' stroke='black' stroke-width='2.4' stroke-linecap='round'/%3E%3C/svg%3E"); }
        .st-key-dock_history { --dock-icon: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'%3E%3Ccircle cx='12' cy='12' r='8' fill='none' stroke='black' stroke-width='2.4'/%3E%3Cpath d='M12 7.2V12l3.2 2' fill='none' stroke='black' stroke-width='2.4' stroke-linecap='round' stroke-linejoin='round'/%3E%3C/svg%3E"); }
        .st-key-dock_song { --dock-icon: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'%3E%3Cpath d='M9 17.2V6.2l9-2v9.2' fill='none' stroke='black' stroke-width='2.4' stroke-linecap='round' stroke-linejoin='round'/%3E%3Ccircle cx='6.6' cy='17.2' r='2.5' fill='none' stroke='black' stroke-width='2.4'/%3E%3Ccircle cx='15.6' cy='15.2' r='2.5' fill='none' stroke='black' stroke-width='2.4'/%3E%3C/svg%3E"); }
        .st-key-dock_recommend { --dock-icon: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'%3E%3Ccircle cx='12' cy='12' r='3.4' fill='none' stroke='black' stroke-width='2.2'/%3E%3Cpath d='M12 2.8v2.2M12 19v2.2M2.8 12h2.2M19 12h2.2M5.4 5.4l1.6 1.6M17 17l1.6 1.6M18.6 5.4L17 7M7 17l-1.6 1.6' fill='none' stroke='black' stroke-width='2.2' stroke-linecap='round'/%3E%3C/svg%3E"); }
        .st-key-dock button[data-testid="stBaseButton-primary"],
        .st-key-dock button[data-testid="stBaseButton-primary"]:hover,
        .st-key-dock button[data-testid="stBaseButton-primary"]:focus {
            color: #1b7fbf !important;
            background: transparent !important;
        }
        .st-key-dock button:hover,
        .st-key-dock button:focus { color: #1b7fbf !important; background: transparent !important; }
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
    places = _places()
    focus = st.session_state.get("map_search")
    here = _here()
    _take_location_from_url(here)
    center = st.session_state.get("map_center") or DEFAULT_CENTER
    zoom = int(st.session_state.get("map_zoom") or DEFAULT_ZOOM)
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
    if here is None and st.session_state.get("loc_denied"):
        st.caption("位置情報をオンにすると、現在地が表示されます。右下のボタンをもう一度押してください。")
    if focus and focus.get("name"):
        _show_place(focus)

    _bottom_nav(_selected_tab())


def _selected_tab() -> str:
    tab = st.session_state.get("bottom_tab") or "search"
    if tab not in {"search", "history", "song", "recommend"}:
        return "search"
    return tab


def _bottom_nav(selected: str) -> None:
    items = (
        ("search", "検索"),
        ("history", "履歴・お気に入り"),
        ("song", "曲"),
        ("recommend", "おすすめ"),
    )
    with st.container(key="dock"):
        columns = st.columns(4, gap="small")
        for column, (key, label) in zip(columns, items):
            with column:
                if st.button(
                    label,
                    key=f"dock_{key}",
                    type="primary" if selected == key else "secondary",
                    width="stretch",
                ):
                    st.session_state.bottom_tab = key
                    st.rerun()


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
