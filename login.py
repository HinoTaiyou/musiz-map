"""ログイン。GitHub の music_app.db と、同じユーザー確認を使う。"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path

try:
    import streamlit as st
except ImportError:
    st = None

DB_PATH = Path(__file__).resolve().parent / "music_app.db"


def init_db() -> None:
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                username TEXT PRIMARY KEY,
                password TEXT NOT NULL,
                email TEXT,
                gender TEXT,
                age_group TEXT,
                genres TEXT
            )
            """
        )
    from share import init_share_db

    init_share_db()


def _hash(password: str) -> str:
    return hashlib.sha256(str.encode(password)).hexdigest()


def create_user(username: str, password: str) -> bool:
    try:
        with sqlite3.connect(DB_PATH) as conn:
            conn.execute(
                "INSERT INTO users (username, password) VALUES (?, ?)",
                (username, _hash(password)),
            )
        return True
    except sqlite3.IntegrityError:
        return False


def verify_user(username: str, password: str) -> bool:
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute(
            "SELECT password FROM users WHERE username = ?",
            (username,),
        ).fetchone()
    return bool(row and row[0] == _hash(password))


def get_user_profile(username: str) -> dict | None:
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute(
            "SELECT email, gender, age_group, genres FROM users WHERE username = ?",
            (username,),
        ).fetchone()
    genres = json.loads(row[3] or "[]") if row is not None else []
    if row is None or not isinstance(genres, list) or not genres:
        return None
    return {
        "gender": row[1],
        "age_group": row[2],
        "genres": genres,
    }


def update_user_profile(username: str, gender: str, age_group: str, genres: list[str]) -> None:
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            UPDATE users
            SET gender = ?, age_group = ?, genres = ?
            WHERE username = ?
            """,
            (gender, age_group, json.dumps(genres, ensure_ascii=False), username),
        )


def current_user() -> str | None:
    user = st.session_state.get("logged_in_user")
    return user if isinstance(user, str) and user else None


def render_auth() -> None:
    st.title("🎵 Music App へようこそ")
    login_tab, signup_tab = st.tabs(["ログイン", "新規アカウント作成"])
    with login_tab:
        with st.form("login_form"):
            username = st.text_input("ユーザーID")
            password = st.text_input("パスワード", type="password")
            if st.form_submit_button("ログイン"):
                if verify_user(username, password):
                    st.session_state.logged_in_user = username
                    st.session_state.chosen_genres = []
                    st.session_state.genre_picks = []
                    st.rerun()
                else:
                    st.error("ユーザーIDまたはパスワードが間違っています。")
    with signup_tab:
        with st.form("signup_form"):
            new_user = st.text_input("新しいユーザーID")
            new_pass = st.text_input("新しいパスワード", type="password")
            confirm_pass = st.text_input("パスワード（確認）", type="password")
            if st.form_submit_button("アカウント作成"):
                if not new_user or not new_pass:
                    st.warning("IDとパスワードを入力してください。")
                elif new_pass != confirm_pass:
                    st.error("パスワードが一致しません。")
                elif create_user(new_user, new_pass):
                    st.success("アカウントを作成しました。ログインタブから入ってください。")
                else:
                    st.error("そのユーザーIDは既に使われています。")


GENRES = [
    "J-POP",
    "ロック",
    "ヒップホップ / R&B",
    "EDM / エレクトロ",
    "ジャズ",
    "クラシック",
    "アニソン / ボカロ",
    "K-POP",
    "洋楽ポップス",
]


def render_genre_picker() -> list[str]:
    """ジャンルのボタン。選んだ名前を、並びのまま返す。"""
    picked = set(st.session_state.get("genre_picks") or [])
    with st.container(key="genres"):
        for start in range(0, len(GENRES), 3):
            columns = st.columns(3)
            for offset, name in enumerate(GENRES[start : start + 3]):
                with columns[offset]:
                    selected = name in picked
                    if st.button(name, key=f"genre_{start + offset}", type="primary" if selected else "secondary"):
                        if selected:
                            picked.discard(name)
                        else:
                            picked.add(name)
                        st.session_state.genre_picks = [genre for genre in GENRES if genre in picked]
                        st.rerun()
    return [genre for genre in GENRES if genre in picked]


def render_genres() -> None:
    st.markdown("<p class='section-title'>好きなジャンル</p>", unsafe_allow_html=True)
    st.caption("ボタンを押して選んでください。もう一度押すと外れます。")
    chosen = render_genre_picker()
    if st.button("このジャンルで始める", key="genre_start", type="primary"):
        if not chosen:
            st.warning("好きなジャンルを1つ以上選んでください。")
        else:
            st.session_state.chosen_genres = chosen
            st.rerun()


def chosen_genres() -> list[str]:
    genres = st.session_state.get("chosen_genres")
    return list(genres) if isinstance(genres, list) and genres else []


def render_profile(username: str) -> None:
    st.markdown("<p class='section-title'>プロフィール設定</p>", unsafe_allow_html=True)
    st.caption(f"{username} さん。音楽の提案に使う内容を入れてください。")
    st.caption("好きなジャンルをボタンで選んでください。もう一度押すと外れます。")
    genres = render_genre_picker()
    with st.form("profile_form"):
        gender_col, age_col = st.columns(2)
        with gender_col:
            gender = st.selectbox("性別", ["選択してください", "男性", "女性", "その他", "回答しない"])
        with age_col:
            age_group = st.selectbox(
                "年代",
                ["選択してください", "10代", "20代", "30代", "40代", "50代", "60代以上"],
            )
        submitted = st.form_submit_button("登録してアプリを始める")
    if submitted:
        if gender == "選択してください" or age_group == "選択してください":
            st.warning("性別と年代を選択してください。")
        elif not genres:
            st.warning("好きなジャンルを1つ以上選んでください。")
        else:
            update_user_profile(username, gender, age_group, genres)
            st.session_state.chosen_genres = genres
            st.rerun()


def render_logout(username: str) -> None:
    info, action = st.columns([4, 1])
    with info:
        st.caption(f"ログイン中: {username}")
    with action:
        if st.button("ログアウト", key="logout"):
            st.session_state.logged_in_user = None
            st.session_state.chosen_genres = []
            st.session_state.genre_picks = []
            st.session_state.map_search = None
            st.session_state.map_history = []
            st.session_state.friend_notice = None
            st.rerun()


init_db()
