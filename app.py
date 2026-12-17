"""画面。起動は streamlit run app.py。"""

from __future__ import annotations

import html
import sys
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

_MUSIC = Path(__file__).resolve().parent.parent / "music_playlist"
if (_MUSIC / "music").is_dir():
    _music_path = str(_MUSIC)
    if _music_path in sys.path:
        sys.path.remove(_music_path)
    sys.path.insert(0, _music_path)

from login import chosen_genres, current_user, get_user_profile, render_auth, render_logout, render_profile
from map.view import label_map
from share import (
    accept_friend,
    decline_friend,
    find_listen,
    friend_listens,
    friend_names,
    incoming_requests,
    remove_friend,
    outgoing_requests,
    request_friend,
    save_listen,
    share_listen,
)
from places import (
    DEFAULT_CENTER,
    DEFAULT_ZOOM,
    PlaceLookupError,
    place_from_label,
    remember_place,
    search_place,
    set_favorite,
)


def main() -> None:
    st.set_page_config(page_title="music-map", layout="centered", initial_sidebar_state="collapsed")
    user = current_user()
    if not user:
        render_auth()
        return
    _styles()
    st.markdown("<div class='topbar'><p class='mark'>music-map</p></div>", unsafe_allow_html=True)
    render_logout(user)
    profile = get_user_profile(user)
    if profile is None:
        render_profile(user)
        return
    if not chosen_genres():
        st.session_state.chosen_genres = list(profile.get("genres") or [])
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
        .block-container {
            max-width: 1200px;
            padding-top: 2.05rem;
            padding-bottom: 6.4rem;
            padding-left: 1.45rem;
            padding-right: 1.45rem;
        }
        .st-key-searchbox { margin-top: 0.35rem; }
        .st-key-musiz-label-map {
            margin-top: 0.75rem;
            padding-left: 0.55rem;
            padding-right: 0.55rem;
            box-sizing: border-box;
        }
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
        .st-key-genres [data-testid="stColumn"] > div,
        .st-key-genres .stElementContainer,
        .st-key-genres .stButton { width: 100%; }
        .st-key-genres .stButton > button {
            width: 100%;
            min-height: 2.8rem;
            white-space: normal;
            border-radius: 999px !important;
            border: 1px solid #d5e2ee !important;
            background: #ffffff !important;
            color: #1b3a5c !important;
            box-shadow: none !important;
        }
        .st-key-genres .stButton > button[data-testid="stBaseButton-primary"] {
            border-color: #1b7fbf !important;
            background: #1b7fbf !important;
            color: #ffffff !important;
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
            width: min(1200px, 100%);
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
        .st-key-dock_history { --dock-icon: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'%3E%3Ccircle cx='12' cy='12' r='8' fill='none' stroke='black' stroke-width='2.4'/%3E%3Cpath d='M12 7.2V12l3.2 2' fill='none' stroke='black' stroke-width='2.4' stroke-linecap='round' stroke-linejoin='round'/%3E%3C/svg%3E"); }
        .st-key-dock_song { --dock-icon: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'%3E%3Cpath d='M9 17.2V6.2l9-2v9.2' fill='none' stroke='black' stroke-width='2.4' stroke-linecap='round' stroke-linejoin='round'/%3E%3Ccircle cx='6.6' cy='17.2' r='2.5' fill='none' stroke='black' stroke-width='2.4'/%3E%3Ccircle cx='15.6' cy='15.2' r='2.5' fill='none' stroke='black' stroke-width='2.4'/%3E%3C/svg%3E"); }
        .st-key-dock_friends { --dock-icon: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'%3E%3Ccircle cx='12' cy='8' r='3.1' fill='none' stroke='black' stroke-width='2.3'/%3E%3Cpath d='M5.4 19.2v-.7c0-2.7 2.7-4.6 6.6-4.6s6.6 1.9 6.6 4.6v.7' fill='none' stroke='black' stroke-width='2.3' stroke-linecap='round'/%3E%3C/svg%3E"); }
        .st-key-dock button[data-testid="stBaseButton-primary"],
        .st-key-dock button[data-testid="stBaseButton-primary"]:hover,
        .st-key-dock button[data-testid="stBaseButton-primary"]:focus {
            color: #1b7fbf !important;
            background: transparent !important;
        }
        .st-key-dock button:hover,
        .st-key-dock button:focus { color: #1b7fbf !important; background: transparent !important; }
        .stApp:has(.st-key-sheet) [data-testid="stMain"] { overflow: hidden !important; }
        .stApp:has(.st-key-sheet) [data-testid="stMainBlockContainer"] {
            height: calc(100vh - 4rem);
            height: calc(100dvh - 4rem);
            max-height: calc(100vh - 4rem);
            max-height: calc(100dvh - 4rem);
            overflow: hidden;
            padding-bottom: 0 !important;
            display: flex;
            flex-direction: column;
        }
        .stApp:has(.st-key-sheet) [data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] {
            position: relative;
            flex: 1 1 auto;
            min-height: 0;
            height: 100%;
            gap: 0 !important;
        }
        .st-key-searchbox [data-testid="stForm"] {
            background: transparent;
            border: 0;
            padding: 0;
        }
        .st-key-searchbox [data-testid="stForm"] > [data-testid="stVerticalBlock"] {
            flex-direction: row;
            align-items: center;
            gap: 0.4rem;
        }
        .st-key-searchbox [data-testid="stTextInput"] { flex: 1 1 auto; }
        .st-key-searchbox [class*="st-key-FormSubmitter"] { flex: 0 0 auto; width: auto; }
        .st-key-searchbox button {
            width: auto; min-height: 2.55rem; height: 2.55rem; padding: 0 0.95rem;
            border-radius: 14px !important;
        }
        .stApp:has(.st-key-sheet) .st-key-musiz-label-map {
            flex: 1 1 0% !important;
            min-height: 0 !important;
            height: auto !important;
            overflow: hidden;
            display: flex !important;
            flex-direction: column !important;
        }
        .stApp:has(.st-key-sheet) .st-key-musiz-label-map > div {
            flex: 1 1 auto;
            min-height: 0;
            height: 100% !important;
        }
        .stApp:has(.st-key-sheet) .st-key-musiz-label-map iframe {
            height: 100% !important;
            min-height: 0 !important;
        }
        .st-key-sheet {
            flex: 0 0 calc((100vh - 4rem) / 2) !important;
            flex-basis: calc((100dvh - 4rem) / 2) !important;
            height: calc((100vh - 4rem) / 2) !important;
            height: calc((100dvh - 4rem) / 2) !important;
            max-height: calc((100vh - 4rem) / 2) !important;
            max-height: calc((100dvh - 4rem) / 2) !important;
            min-height: 0 !important;
            overflow-x: hidden !important;
            overflow-y: auto !important;
            overscroll-behavior: contain;
            background: #f4f8fc;
            border-radius: 22px 22px 0 0;
            box-shadow: 0 -12px 32px rgba(22, 50, 74, 0.14);
            border-top: 1px solid #e3ebf3;
            padding: 0 0.15rem calc(5.2rem + env(safe-area-inset-bottom));
        }
        .st-key-sheet .st-key-sheet_hide {
            position: sticky; top: 0; z-index: 3; background: #f4f8fc;
            width: 100% !important; align-self: stretch !important;
            display: flex !important; justify-content: center !important;
        }
        .st-key-sheet .st-key-sheet_hide .stButton { width: auto !important; }
        .st-key-sheet .st-key-sheet_hide button,
        .st-key-sheet .st-key-sheet_hide button:hover,
        .st-key-sheet .st-key-sheet_hide button:focus {
            width: auto !important;
            margin: 0 auto;
            background: #f4f8fc !important;
            color: #5c6b7a !important;
            border: 0 !important;
            box-shadow: none !important;
            min-height: 1.8rem;
            padding: 0.15rem 0.8rem 0.3rem !important;
            font-size: 0.78rem;
        }
        .st-key-sheet .st-key-sheet_hide button p { text-align: center; }
        .st-key-sheet .st-key-sheet_hide button p::before {
            content: "";
            display: block;
            width: 2.4rem;
            height: 0.28rem;
            margin: 0.1rem auto 0.2rem;
            border-radius: 999px;
            background: #c9d3dc;
        }
        .stMarkdown .place-card,
        .st-key-placehead {
            margin: 0.2rem 0 0.15rem; padding: 0.9rem 1rem; background: #ffffff;
            border-radius: 18px; box-shadow: 0 8px 24px rgba(22, 50, 74, 0.08);
        }
        .st-key-placehead { padding: 0.9rem 0.55rem 0.9rem 1rem; }
        .st-key-fav_on button, .st-key-fav_on button:hover, .st-key-fav_on button:focus,
        .st-key-fav_off button, .st-key-fav_off button:hover, .st-key-fav_off button:focus {
            width: 3.6rem; min-width: 3.6rem; min-height: 3.6rem;
            margin-left: auto; padding: 0 !important;
            border: 0 !important; border-radius: 999px !important;
            background: transparent !important; box-shadow: none !important;
            font-size: 2.6rem; line-height: 1;
        }
        .st-key-fav_off button, .st-key-fav_off button:hover, .st-key-fav_off button:focus { color: #5c6b7a !important; }
        .st-key-fav_on button, .st-key-fav_on button:hover, .st-key-fav_on button:focus { color: #1b7fbf !important; }
        .stMarkdown .songs-when { margin: 0; color: #5c6b7a; font-size: 0.8rem; font-weight: 700; }
        .stMarkdown .songs-context { margin: 0.1rem 0 0.35rem; color: #5c6b7a; font-size: 0.85rem; font-weight: 700; }
        .stMarkdown .moods { margin: 0 0 0.4rem; }
        .stMarkdown .mood {
            display: inline-block; margin: 0 0.35rem 0.3rem 0; padding: 0.15rem 0.7rem;
            background: #e3f1fb; color: #1b7fbf; border-radius: 999px; font-size: 0.8rem; font-weight: 700;
        }
        .stMarkdown .song-card {
            margin: 0.6rem 0 0.2rem; padding: 0.85rem 1rem; background: #ffffff;
            border-radius: 18px; box-shadow: 0 8px 24px rgba(22, 50, 74, 0.08);
        }
        .stMarkdown .song-title { margin: 0; color: #16324a; font-size: 1.05rem; font-weight: 700; }
        .stMarkdown .song-artist { margin: 0.1rem 0 0; color: #5c6b7a; font-size: 0.85rem; }
        .stMarkdown .song-reason { margin: 0.4rem 0 0; color: #1c2833; font-size: 0.85rem; font-weight: 500; }
        .stMarkdown .app-links { margin-top: 0.6rem; }
        .stMarkdown .app-link {
            display: inline-block; margin: 0 0.4rem 0.3rem 0; padding: 0.25rem 0.75rem;
            border: 1px solid #1b7fbf; background: #1b7fbf; color: #ffffff !important;
            border-radius: 999px; font-size: 0.8rem; font-weight: 700; text-decoration: none;
        }
        .stMarkdown .app-link.search { background: #ffffff; color: #1b7fbf !important; }
        .st-key-songs [class*="st-key-player_youtube"] iframe { height: 200px !important; min-height: 0 !important; border-radius: 12px; }
        .st-key-songs [class*="st-key-player_spotify"] iframe { height: 80px !important; min-height: 0 !important; border-radius: 12px; }
        .st-key-friendactions { margin-top: 0.85rem; }
        .st-key-friendactions [data-testid="stHorizontalBlock"] {
            justify-content: center;
            gap: 0.8rem !important;
            flex-wrap: nowrap !important;
        }
        .st-key-friendactions [data-testid="stColumn"] {
            flex: 0 0 7.6rem !important;
            width: 7.6rem !important;
            min-width: 0 !important;
        }
        .st-key-friendactions .stButton > button,
        .st-key-friendactions .stButton > button:hover,
        .st-key-friendactions .stButton > button:focus {
            width: 7.6rem !important; height: 7.6rem !important; min-height: 7.6rem !important;
            padding: 0.7rem 0.4rem !important; border-radius: 22px !important;
            background: #ffffff !important; color: #1b7fbf !important;
            border: 1px solid #e3ebf3 !important;
            box-shadow: 0 10px 24px rgba(22, 50, 74, 0.07) !important;
        }
        .st-key-friendactions .stButton > button p { margin: 0; color: #16324a; font-size: 0.95rem; font-weight: 700; }
        .st-key-friendactions .stButton > button::before {
            content: ""; display: block; width: 1.7rem; height: 1.7rem; margin: 0 auto 0.35rem;
            background: currentColor;
            -webkit-mask: var(--friend-icon) center / contain no-repeat;
            mask: var(--friend-icon) center / contain no-repeat;
        }
        .st-key-friend_open_request { --friend-icon: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'%3E%3Crect x='3' y='5.5' width='18' height='13' rx='2.2' fill='none' stroke='black' stroke-width='2'/%3E%3Cpath d='M4 7.5l8 6 8-6' fill='none' stroke='black' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'/%3E%3C/svg%3E"); }
        .st-key-friend_open_check { --friend-icon: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'%3E%3Cpath d='M12 19.2s-6.4-3.9-8.4-7.4C1.8 8.8 3 5.6 6.2 4.8c1.9-.5 3.6.3 5.8 2.8 2.2-2.5 3.9-3.3 5.8-2.8 3.2.8 4.4 4 2.6 7-2 3.5-8.4 7.4-8.4 7.4z' fill='black'/%3E%3C/svg%3E"); }
        .st-key-friend_open_list { --friend-icon: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'%3E%3Ccircle cx='9' cy='8' r='2.5' fill='none' stroke='black' stroke-width='2'/%3E%3Ccircle cx='16' cy='9' r='2' fill='none' stroke='black' stroke-width='2'/%3E%3Cpath d='M4.2 17.5v-.4c0-2.1 2.1-3.6 4.8-3.6s4.8 1.5 4.8 3.6v.4M13.2 17.5v-.3c0-1.6 1.2-2.8 2.8-2.8 1.5 0 2.8 1 2.8 2.6v.5' fill='none' stroke='black' stroke-width='2' stroke-linecap='round'/%3E%3C/svg%3E"); }
        .st-key-friendactions .stButton > button[data-testid="stBaseButton-primary"],
        .st-key-friendactions .stButton > button[data-testid="stBaseButton-primary"]:hover {
            background: #1b7fbf !important; color: #ffffff !important; border-color: transparent !important;
        }
        .st-key-friendactions .stButton > button[data-testid="stBaseButton-primary"] p { color: #ffffff; }
        .st-key-friendrequest, .st-key-friendcheck {
            width: 100% !important; max-width: none !important; align-self: stretch !important;
            box-sizing: border-box;
            margin-top: 0.85rem; background: #ffffff; border-radius: 20px;
            box-shadow: 0 10px 28px rgba(22, 50, 74, 0.08); padding: 0.85rem 1rem 0.75rem;
        }
        .st-key-friendcheck [class*="st-key-remove_"] button,
        .st-key-friendcheck [class*="st-key-remove_"] button:hover,
        .st-key-friendcheck [class*="st-key-decline_"] button,
        .st-key-friendcheck [class*="st-key-decline_"] button:hover {
            min-height: 2.2rem; border-radius: 12px !important;
            background: #ffffff !important; color: #b23b3b !important;
            border: 1px solid #e7b4b4 !important; box-shadow: none !important;
        }
        .st-key-friendrequest [data-testid="stForm"] { border: 0; padding: 0; background: transparent; }
        .st-key-friendrequest [data-testid="stTextInput"] input {
            border-radius: 14px; border: 1px solid #d7e3ee; background: #f5f9fc; min-height: 2.7rem;
        }
        .st-key-friendrequest [class*="FormSubmitter"],
        .st-key-friendrequest .stFormSubmitButton { width: 100% !important; }
        .st-key-friendrequest .stFormSubmitButton button,
        .st-key-friendrequest .stFormSubmitButton button:hover,
        .st-key-friendrequest .stFormSubmitButton button:focus {
            width: 100% !important; min-height: 2.7rem; border-radius: 14px !important;
            background: #1b7fbf !important; color: #ffffff !important; border: 0 !important;
            box-shadow: none !important;
        }
        .st-key-sheet [class*="st-key-friendlisten_"],
        .st-key-sheet [class*="st-key-minelisten_"] {
            background: #ffffff; border-radius: 16px;
            box-shadow: 0 8px 20px rgba(22, 50, 74, 0.06);
            padding: 0.8rem 0.95rem 0.45rem; margin: 0.5rem 0 0;
        }
        .stMarkdown .listen-who { margin: 0; color: #1b7fbf; font-size: 0.78rem; font-weight: 700; }
        .stMarkdown .listen-place { margin: 0.28rem 0 0; color: #16324a; font-size: 1.02rem; font-weight: 700; }
        .stMarkdown .listen-song { margin: 0.18rem 0 0; color: #16324a; font-weight: 700; }
        .stMarkdown .listen-song span { color: #5c6b7a; font-weight: 600; }
        .stMarkdown .pending-title { margin: 0.9rem 0 0.1rem; color: #5c6b7a; font-size: 0.75rem; font-weight: 700; }
        .stMarkdown .pending-empty { margin: 0.35rem 0 0.15rem; color: #8b98a5; font-size: 0.85rem; }
        .stMarkdown .pending-row { display: flex; align-items: center; gap: 0.7rem; padding: 0.6rem 0.05rem; border-top: 1px solid #eef3f8; }
        .stMarkdown .pending-row .avatar {
            width: 2.1rem; height: 2.1rem; border-radius: 999px; background: #e7f3fb; color: #1b7fbf;
            display: grid; place-items: center; font-weight: 700;
        }
        .stMarkdown .pending-row .name { flex: 1; color: #16324a; font-weight: 700; }
        .stMarkdown .pending-row .state { color: #1b7fbf; background: #e7f3fb; border-radius: 999px; padding: 0.18rem 0.6rem; font-size: 0.72rem; font-weight: 700; }
        .st-key-sheet [class*="st-key-history_"] button,
        .st-key-sheet [class*="st-key-favorite_"] button,
        .st-key-sheet [class*="st-key-song_"] button,
        .st-key-sheet [class*="st-key-friendlisten_"] .stButton > button,
        .st-key-sheet [class*="st-key-minelisten_"] .stButton > button {
            background: #ffffff !important;
            color: #16324a !important;
            border: 1px solid #e3ebf3 !important;
            box-shadow: none !important;
        }
        .st-key-sheet [class*="st-key-friendlisten_"] .stButton > button,
        .st-key-sheet [class*="st-key-minelisten_"] .stButton > button {
            background: transparent !important; color: #1b7fbf !important; border: 0 !important;
            min-height: 2rem; justify-content: flex-start;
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
    st.session_state.map_zoom = 16.0
    st.session_state.map_search = place
    st.session_state.map_move = int(st.session_state.get("map_move") or 0) + 1
    st.session_state.bottom_tab = "song"
    st.session_state.sheet_hidden = False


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
    _search_panel(places)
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
    user = current_user() or ""
    shared = []
    if user:
        shared = [
            {
                "username": item["username"],
                "name": item["name"],
                "lat": item["lat"],
                "lon": item["lon"],
                "song": item["song"],
                "artist": item["artist"],
            }
            for item in friend_listens(user)
        ]
    picked = label_map(
        lat=float(center[0]),
        lon=float(center[1]),
        zoom=zoom,
        move=int(st.session_state.get("map_move") or 0),
        pin=pin,
        favorites=stars,
        shares=shared,
        here={"lat": here[0], "lon": here[1]} if here else None,
    )
    if isinstance(picked, dict) and picked.get("kind") == "here" and picked.get("id") != st.session_state.get("here_click_id"):
        try:
            here_point = (float(picked["lat"]), float(picked["lon"]))
        except (KeyError, TypeError, ValueError):
            here_point = None
        if here_point and -90 <= here_point[0] <= 90 and -180 <= here_point[1] <= 180:
            st.session_state.here_click_id = picked.get("id")
            st.query_params["lat"] = str(here_point[0])
            st.query_params["lon"] = str(here_point[1])
            _return_here(here_point)
            st.rerun()
    if isinstance(picked, dict) and picked.get("kind") != "here" and picked.get("id") != st.session_state.get("label_click_id"):
        place = place_from_label(picked)
        if place is not None:
            place = {
                **place,
                "kind": str(picked.get("kind") or ""),
                "subclass": str(picked.get("subclass") or ""),
                "layer": str(picked.get("layer") or ""),
            }
            st.session_state.label_click_id = picked.get("id")
            st.session_state.map_history = remember_place(places, place)
            _focus(place)
            st.rerun()
    if here is None and st.session_state.get("loc_denied"):
        st.caption("位置情報をオンにすると、現在地が表示されます。右下のボタンをもう一度押してください。")
    tab = _selected_tab()
    if tab == "history":
        _show_history(places)
    elif tab == "friends":
        _show_friends(user)
    elif tab == "song" and focus and focus.get("name"):
        _show_place(user, focus)

    _bottom_nav(tab)


def _search_panel(places) -> None:
    with st.container(key="searchbox"):
        _search_form(places)


def _search_form(places) -> None:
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


def _selected_tab() -> str | None:
    tab = st.session_state.get("bottom_tab")
    if tab in {"history", "song", "friends"}:
        return tab
    return None


def _bottom_nav(selected: str | None) -> None:
    items = (
        ("history", "履歴・お気に入り"),
        ("song", "曲"),
        ("friends", "友達"),
    )
    with st.container(key="dock"):
        columns = st.columns(3, gap="small")
        for column, (key, label) in zip(columns, items):
            with column:
                if st.button(
                    label,
                    key=f"dock_{key}",
                    type="primary" if selected == key else "secondary",
                    width="stretch",
                ):
                    st.session_state.bottom_tab = key
                    st.session_state.sheet_hidden = False
                    st.rerun()


class _Sheet:
    """下半分に、履歴・友達・その場所の曲を出す。"""

    def __init__(self) -> None:
        self._box = None

    def __enter__(self) -> bool:
        if st.session_state.get("sheet_hidden"):
            return False
        self._box = st.container(key="sheet")
        self._box.__enter__()
        if st.button("下に隠す", key="sheet_hide"):
            st.session_state.sheet_hidden = True
            st.rerun()
        return True

    def __exit__(self, exc_type, exc, tb) -> bool:
        if self._box is not None:
            return bool(self._box.__exit__(exc_type, exc, tb))
        return False


def _show_history(places: list) -> None:
    with _Sheet() as opened:
        if opened:
            _history_list(places)


def _show_friends(username: str) -> None:
    with _Sheet() as opened:
        if opened:
            _friends_panel(username)


def _history_list(places: list) -> None:
    st.markdown("<p class='section-title'>履歴</p>", unsafe_allow_html=True)
    if places:
        for index, place in enumerate(places):
            _place_button(place, f"history_{index}")
    else:
        st.caption("場所を選ぶと、ここに残ります。")
    favorites = [place for place in places if place.get("favorite")]
    st.markdown("<p class='section-title'>お気に入り</p>", unsafe_allow_html=True)
    if favorites:
        for index, place in enumerate(favorites):
            _place_button(place, f"favorite_{index}", starred=True)
    else:
        st.caption("星を押すと、ここに残ります。")


def _place_button(place, key: str, starred: bool = False) -> None:
    name = str(place.get("name") or "選んだ場所")
    song = str(place.get("song") or "")
    artist = str(place.get("artist") or "")
    mark = "★ " if starred or place.get("favorite") else ""
    label = f"{mark}{name}　{song} / {artist}" if song and artist else f"{mark}{name}"
    if st.button(label, key=key):
        _focus(place)
        st.rerun()


def _toggle_favorite(place) -> None:
    favorite = not any(
        item.get("favorite") and abs(float(item.get("lat") or 0) - float(place["lat"])) < 0.0001
        and abs(float(item.get("lon") or 0) - float(place["lon"])) < 0.0001
        for item in _places()
    )
    updated = set_favorite(remember_place(_places(), place), place, favorite)
    st.session_state.map_history = updated
    st.session_state.map_search = {**place, "favorite": favorite}
    st.rerun()


@st.cache_data(ttl=600, show_spinner="この場所の曲を選んでいます")
def _cached_place_songs(
    name: str, lat: float, lon: float, kind: str, subclass: str, layer: str, genres: tuple[str, ...]
) -> dict:
    from music.for_place import recommend_for_place

    return recommend_for_place(
        {"name": name, "lat": lat, "lon": lon, "kind": kind, "subclass": subclass, "layer": layer},
        genres=list(genres),
    )


def _place_recommendation(place) -> dict | None:
    try:
        result = _cached_place_songs(
            str(place.get("name") or ""),
            round(float(place["lat"]), 5),
            round(float(place["lon"]), 5),
            str(place.get("kind") or ""),
            str(place.get("subclass") or ""),
            str(place.get("layer") or ""),
            tuple(chosen_genres()),
        )
    except Exception:
        return None
    return result if isinstance(result, dict) else None


def _show_place(username: str, place) -> None:
    if not place:
        return
    with _Sheet() as opened:
        if not opened:
            return
        _place_card(place)
        result = _place_recommendation(place) or {}
        songs = [song for song in result.get("songs") or [] if isinstance(song, dict)]
        _song_heading(result)
        if chosen_genres():
            st.caption("好きなジャンル（" + "・".join(chosen_genres()) + "）を優先して選んでいます")
        if not songs:
            st.caption("この場所では曲を選べませんでした。")
        with st.container(key="songs"):
            for index, song in enumerate(songs[:5]):
                _song_card(song, index)
        shown = place
        if songs and not str(place.get("song") or "").strip():
            shown = {**place, "song": str(songs[0].get("title") or ""), "artist": str(songs[0].get("artist") or "")}
            st.session_state.map_search = shown
            st.session_state.map_history = remember_place(_places(), shown)
        _keep_listen(username, shown)


def _song_heading(result: dict) -> None:
    context = result.get("context") if isinstance(result.get("context"), dict) else {}
    weather = str(context.get("weather") or "天気不明")
    sun = f"（日の入り {context['sunset']}）" if context.get("sunset") else ""
    when = " ・ ".join(
        part
        for part in (
            str(context.get("place_type") or ""),
            weather,
            f"{context.get('time_of_day') or ''}{sun}",
            f"{context.get('season') or ''}（{context.get('month') or ''}月{context.get('day') or ''}日）"
            if context.get("month")
            else str(context.get("season") or ""),
        )
        if part
    )
    moods = "".join(
        f"<span class='mood'>{html.escape(str(item.get('tag') or ''))}</span>"
        for item in result.get("moods") or []
        if isinstance(item, dict) and item.get("tag")
    )
    st.markdown(
        "<p class='section-title songs-title'>この場所に合う曲</p>"
        "<p class='songs-when now'>今の日時で選んでいます</p>"
        + (f"<p class='songs-context'>{html.escape(when)}</p>" if when else "")
        + (f"<div class='moods'>{moods}</div>" if moods else ""),
        unsafe_allow_html=True,
    )


def _song_card(song: dict, index: int) -> None:
    links = ""
    for link in song.get("links") or []:
        if not isinstance(link, dict) or not link.get("url"):
            continue
        label = str(link.get("label") or "")
        if not link.get("direct"):
            label += " で探す"
        css = "app-link" if link.get("direct") else "app-link search"
        links += (
            f"<a class='{css}' href='{html.escape(str(link['url']))}' target='_blank' rel='noopener'>"
            f"{html.escape(label)}</a>"
        )
    st.markdown(
        "<div class='song-card'>"
        f"<p class='song-title'>{html.escape(str(song.get('title') or ''))}</p>"
        f"<p class='song-artist'>{html.escape(str(song.get('artist') or ''))}</p>"
        f"<p class='song-reason'>{html.escape(str(song.get('reason') or ''))}</p>"
        f"<div class='app-links'>{links}</div>"
        "</div>",
        unsafe_allow_html=True,
    )
    players = song.get("players") if isinstance(song.get("players"), dict) else {}
    if players.get("youtube_embed"):
        with st.container(key=f"player_youtube_{index}"):
            components.iframe(str(players["youtube_embed"]), height=200)
    elif players.get("spotify_embed"):
        with st.container(key=f"player_spotify_{index}"):
            components.iframe(str(players["spotify_embed"]), height=80)
    elif players.get("apple_preview"):
        st.audio(str(players["apple_preview"]))


def _place_card(place) -> None:
    detail = str(place.get("detail") or place.get("kind") or "")
    address = str(place.get("address") or "")
    meta = " · ".join(part for part in (detail, address) if part)
    song = str(place.get("song") or "")
    artist = str(place.get("artist") or "")
    song_line = f"{html.escape(song)} / {html.escape(artist)}" if song and artist else ""
    favorite = any(
        item.get("favorite")
        and abs(float(item.get("lat") or 0) - float(place.get("lat") or 0)) < 0.0001
        and abs(float(item.get("lon") or 0) - float(place.get("lon") or 0)) < 0.0001
        for item in _places()
    )
    with st.container(key="placehead"):
        info, star = st.columns([6, 1], vertical_alignment="center")
        with info:
            st.markdown(
                f"<p class='place-name'>{html.escape(str(place.get('name') or ''))}</p>"
                + (f"<p class='place-meta'>{html.escape(meta)}</p>" if meta else "")
                + (f"<p class='place-kicker'>この場所の曲</p><p class='place-song'>{song_line}</p>" if song_line else ""),
                unsafe_allow_html=True,
            )
        with star:
            if st.button("★" if favorite else "☆", key="fav_on" if favorite else "fav_off", help="お気に入り"):
                _toggle_favorite(place)
    preview = place.get("preview")
    if preview:
        st.audio(preview)


def _keep_listen(username: str, place) -> None:
    song = str(place.get("song") or "").strip()
    artist = str(place.get("artist") or "").strip()
    if not username or not song or not artist:
        return
    saved = find_listen(username, place)
    if saved is None:
        if st.button("この曲と場所を残す", key="keep_listen"):
            if save_listen(username, place) is None:
                st.warning("この曲は残せませんでした。")
            else:
                st.rerun()
        return
    if saved["shared"]:
        if st.button("友達には非公開に戻す", key="hide_listen"):
            share_listen(username, saved["id"], False)
            st.rerun()
        return
    if st.button("友達に見せる", key="share_listen"):
        share_listen(username, saved["id"], True)
        st.rerun()


def _friends_panel(username: str) -> None:
    st.markdown("<p class='section-title'>友達が聞いた曲</p>", unsafe_allow_html=True)
    notice = st.session_state.pop("friend_notice", None)
    if isinstance(notice, str) and notice:
        st.success(notice)
    shared = friend_listens(username)
    if not shared:
        st.caption("まだありません。")
    for item in shared:
        with st.container(key=f"friendlisten_{item['id']}"):
            st.markdown(
                "<div class='listen-card'>"
                f"<p class='listen-who'>{html.escape(str(item['username']))}</p>"
                f"<p class='listen-place'>{html.escape(str(item['name']))}</p>"
                f"<p class='listen-song'>{html.escape(str(item['song']))}"
                f"<span> / {html.escape(str(item['artist']))}</span></p>"
                "</div>",
                unsafe_allow_html=True,
            )
            if st.button("この場所を見る", key=f"friend_song_{item['id']}"):
                _focus(item)
                st.rerun()
    panel = st.session_state.get("friend_panel")
    with st.container(key="friendactions"):
        request_col, check_col, list_col = st.columns(3, gap="small")
        with request_col:
            if st.button("申請", key="friend_open_request", type="primary" if panel == "request" else "secondary"):
                st.session_state.friend_panel = None if panel == "request" else "request"
                st.rerun()
        with check_col:
            if st.button("申請の確認", key="friend_open_check", type="primary" if panel == "check" else "secondary"):
                st.session_state.friend_panel = None if panel == "check" else "check"
                st.rerun()
        with list_col:
            if st.button("友達の確認", key="friend_open_list", type="primary" if panel == "list" else "secondary"):
                st.session_state.friend_panel = None if panel == "list" else "list"
                st.rerun()
    if panel == "request":
        _friend_request_panel(username)
    elif panel == "check":
        _friend_check_panel(username)
    elif panel == "list":
        _friend_list_panel(username)


def _friend_request_panel(username: str) -> None:
    with st.container(key="friendrequest"):
        with st.form("friend_request"):
            other = st.text_input("友達のユーザーID", placeholder="ユーザーID", label_visibility="collapsed")
            submitted = st.form_submit_button("申請する")
        if submitted:
            _send_friend_request(username, other)
        st.markdown("<p class='pending-title'>申請中</p>", unsafe_allow_html=True)
        waiting = outgoing_requests(username)
        if not waiting:
            st.markdown("<p class='pending-empty'>申請中の人はいません。</p>", unsafe_allow_html=True)
        else:
            rows = []
            for name in waiting:
                rows.append(
                    "<div class='pending-row'>"
                    f"<span class='avatar'>{html.escape(name[:1])}</span>"
                    f"<span class='name'>{html.escape(name)}</span>"
                    "<span class='state'>申請中</span></div>"
                )
            st.markdown("".join(rows), unsafe_allow_html=True)


def _friend_check_panel(username: str) -> None:
    pending = incoming_requests(username)
    with st.container(key="friendcheck"):
        st.markdown("<p class='pending-title'>届いた申請</p>", unsafe_allow_html=True)
        if not pending:
            st.markdown("<p class='pending-empty'>届いている申請はありません。</p>", unsafe_allow_html=True)
        for name in pending:
            st.markdown(
                "<div class='pending-row'>"
                f"<span class='avatar'>{html.escape(name[:1])}</span>"
                f"<span class='name'>{html.escape(name)}</span></div>",
                unsafe_allow_html=True,
            )
            accept, decline = st.columns(2, gap="small")
            if accept.button("承諾", key=f"accept_{name}"):
                accept_friend(username, name)
                st.rerun()
            if decline.button("断る", key=f"decline_{name}"):
                decline_friend(username, name)
                st.rerun()


def _friend_list_panel(username: str) -> None:
    names = friend_names(username)
    with st.container(key="friendcheck"):
        st.markdown("<p class='pending-title'>友達</p>", unsafe_allow_html=True)
        if not names:
            st.markdown("<p class='pending-empty'>まだ友達はいません。</p>", unsafe_allow_html=True)
        for name in names:
            who, remove = st.columns([3, 1], vertical_alignment="center")
            with who:
                st.markdown(
                    "<div class='pending-row'>"
                    f"<span class='avatar'>{html.escape(name[:1])}</span>"
                    f"<span class='name'>{html.escape(name)}</span></div>",
                    unsafe_allow_html=True,
                )
            with remove:
                if st.button("削除", key=f"remove_{name}"):
                    remove_friend(username, name)
                    st.rerun()


def _send_friend_request(username: str, other: str) -> None:
    name = other.strip()
    if not name:
        st.warning("ユーザーIDを入力してください。")
        return
    result = request_friend(username, name)
    if result == "sent":
        st.session_state.friend_notice = f"{name} さんに申請を送りました。"
        st.rerun()
    if result == "accepted":
        st.session_state.friend_notice = f"{name} さんと友達になりました。"
        st.rerun()
    if result == "already":
        st.info("すでに申請済みか、友達です。")
        return
    if result == "self":
        st.warning("自分自身には申請できません。")
        return
    st.error("そのユーザーIDは見つかりません。")


if __name__ == "__main__":
    main()
