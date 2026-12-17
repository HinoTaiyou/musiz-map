"""軽い公開ページ。Streamlit を使わず、ログインと地図を出す。"""

from __future__ import annotations

import base64
import hashlib
import hmac
import html
import json
import os
import secrets
import sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlparse

import login
import share
from login import (
    GENRES,
    create_user,
    get_user_profile,
    update_user_profile,
    verify_user,
)
from places import (
    DEFAULT_CENTER,
    DEFAULT_ZOOM,
    PlaceLookupError,
    fetch_preview,
    listen_pins,
    place_from_label,
    remember_place,
    search_place,
)
from share import (
    accept_friend,
    decline_friend,
    find_listen,
    friend_listens,
    friend_names,
    incoming_requests,
    my_listens,
    outgoing_requests,
    request_friend,
    save_listen,
    share_listen,
)

ROOT = Path(__file__).resolve().parent
MAP_FILE = ROOT / "map" / "index.html"
SECRET_FILE = ROOT / ".session-secret"
GENDERS = ("男性", "女性", "その他", "回答しない")
AGES = ("10代", "20代", "30代", "40代", "50代", "60代以上")
TABS = {"history": "履歴・お気に入り", "song": "曲", "friends": "友達"}


def _secret() -> bytes:
    env = os.environ.get("MUSIZ_SECRET")
    if env:
        return env.encode()
    if SECRET_FILE.exists():
        return SECRET_FILE.read_bytes()
    value = secrets.token_bytes(32)
    SECRET_FILE.write_bytes(value)
    return value


def _seal(username: str) -> str:
    raw = base64.urlsafe_b64encode(username.encode()).decode().rstrip("=")
    mac = hmac.new(_secret(), raw.encode(), hashlib.sha256).hexdigest()
    return f"{raw}.{mac}"


def _open_seal(token: str) -> str | None:
    if not token or "." not in token:
        return None
    raw, mac = token.rsplit(".", 1)
    expected = hmac.new(_secret(), raw.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, mac):
        return None
    try:
        name = base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4)).decode()
    except (ValueError, UnicodeError):
        return None
    if not name or not _user_exists(name):
        return None
    return name


def _user_exists(username: str) -> bool:
    with sqlite3.connect(login.DB_PATH) as conn:
        row = conn.execute("SELECT 1 FROM users WHERE username = ?", (username,)).fetchone()
    return row is not None


def _ensure_state() -> None:
    with sqlite3.connect(login.DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS ui_state (
                username TEXT PRIMARY KEY,
                payload TEXT NOT NULL
            )
            """
        )


def _blank() -> dict:
    return {
        "center": [DEFAULT_CENTER[0], DEFAULT_CENTER[1]],
        "zoom": DEFAULT_ZOOM,
        "move": 0,
        "focus": None,
        "history": [],
        "tab": "history",
        "here": None,
        "loc_denied": False,
    }


def _load_state(username: str) -> dict:
    _ensure_state()
    with sqlite3.connect(login.DB_PATH) as conn:
        row = conn.execute("SELECT payload FROM ui_state WHERE username = ?", (username,)).fetchone()
    state = _blank()
    if row is None:
        return state
    try:
        saved = json.loads(row[0])
    except (TypeError, ValueError):
        return state
    if isinstance(saved, dict):
        state.update(saved)
    if state.get("tab") not in TABS:
        state["tab"] = "history"
    if not isinstance(state.get("history"), list):
        state["history"] = []
    return state


def _save_state(username: str, state: dict) -> None:
    _ensure_state()
    with sqlite3.connect(login.DB_PATH) as conn:
        conn.execute(
            """
            INSERT INTO ui_state (username, payload) VALUES (?, ?)
            ON CONFLICT(username) DO UPDATE SET payload = excluded.payload
            """,
            (username, json.dumps(state, ensure_ascii=False)),
        )


def _focus(state: dict, place: dict, remember: bool) -> None:
    focused = {
        "name": str(place.get("name") or ""),
        "lat": float(place["lat"]),
        "lon": float(place["lon"]),
        "kind": str(place.get("kind") or ""),
        "detail": str(place.get("detail") or place.get("kind") or ""),
        "address": str(place.get("address") or ""),
        "song": str(place.get("song") or ""),
        "artist": str(place.get("artist") or ""),
        "preview": str(place.get("preview") or ""),
    }
    state["center"] = [focused["lat"], focused["lon"]]
    state["zoom"] = 16.0
    state["move"] = int(state.get("move") or 0) + 1
    state["focus"] = focused
    if remember:
        state["history"] = remember_place(list(state.get("history") or []), focused)


def _h(value: object) -> str:
    return html.escape(str(value or ""), quote=True)


def _cookie(token: str, secure: bool, clear: bool = False) -> str:
    parts = [
        f"musiz={token}",
        "Path=/",
        "HttpOnly",
        "SameSite=Lax",
        "Max-Age=0" if clear else "Max-Age=2592000",
    ]
    if secure:
        parts.append("Secure")
    return "; ".join(parts)


def _layout(title: str, body: str) -> bytes:
    page = f"""<!DOCTYPE html>
<html lang="ja">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{_h(title)}</title>
  <style>
    :root {{ color-scheme: light; }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0; color: #1c2833;
      font-family: "Hiragino Sans", "Hiragino Kaku Gothic ProN", "Avenir Next", "Segoe UI", sans-serif;
      background: linear-gradient(180deg, #c5e4f7 0px, #f4f8fc 240px, #f4f8fc 100%);
    }}
    main {{ max-width: 760px; margin: 0 auto; padding: 1.2rem 1rem 6.4rem; }}
    h1 {{ font-size: 1.8rem; margin: 0.4rem 0 1rem; }}
    .mark {{ margin: 0; color: #1b7fbf; font-size: 1.15rem; font-weight: 700; }}
    .top {{ display: flex; justify-content: space-between; align-items: center; gap: 1rem; }}
    .who {{ color: #5c6b7a; font-size: 0.92rem; }}
    button, .tab {{
      border: 0; border-radius: 12px; min-height: 2.6rem; font-weight: 700;
      background: #1b3a5c; color: #fff; padding: 0.4rem 0.9rem; cursor: pointer;
    }}
    button.ghost {{ background: #e7eef5; color: #1b3a5c; }}
    button.on {{ background: #1b7fbf; }}
    input, select {{
      width: 100%; border: 1px solid #d5e0ea; border-radius: 12px;
      min-height: 2.7rem; padding: 0.4rem 0.7rem; background: #fff; font: inherit;
    }}
    form.stack {{ display: grid; gap: 0.7rem; background: #fff; border: 1px solid #e3ebf3; border-radius: 16px; padding: 1rem; }}
    .note {{ color: #1b3a5c; background: #fff; border-radius: 12px; padding: 0.7rem 0.9rem; }}
    .note.error {{ color: #8d2d2d; }}
    .search {{ display: grid; gap: 0.6rem; margin: 0.8rem 0; }}
    iframe {{
      width: 100%; border: 1px solid #e3ebf3; border-radius: 24px; background: #e7eef2;
      height: calc(100vh - 11.5rem); min-height: 280px;
    }}
    .place {{ background: #fff; border-radius: 18px; padding: 0.9rem 1rem; margin-top: 0.8rem; box-shadow: 0 8px 24px rgba(22, 50, 74, 0.08); }}
    .place p {{ margin: 0.2rem 0; }}
    .song {{ font-weight: 700; }}
    .dock {{
      position: fixed; left: 0; right: 0; bottom: 0; display: grid; grid-template-columns: repeat(3, 1fr);
      gap: 0.4rem; padding: 0.6rem 0.8rem calc(0.6rem + env(safe-area-inset-bottom));
      background: rgba(255,255,255,0.98); border-top: 1px solid #e6edf3;
    }}
    .dock button {{ width: 100%; background: transparent; color: #5c6b7a; }}
    .dock button.on {{ color: #1b7fbf; background: transparent; }}
    .list {{ display: grid; gap: 0.45rem; margin-top: 0.8rem; }}
    .list button {{ text-align: left; }}
    .row {{ display: flex; gap: 0.4rem; align-items: center; }}
    .row span {{ flex: 1; }}
    .genres {{ display: flex; flex-wrap: wrap; gap: 0.45rem; }}
    .genres label {{ background: #e7eef5; color: #1b3a5c; border-radius: 999px; padding: 0.45rem 0.7rem; font-weight: 700; }}
    .genres input {{ width: auto; min-height: 0; }}
    .pair {{ display: grid; grid-template-columns: 1fr 1fr; gap: 0.6rem; }}
    .panes {{ display: flex; gap: 1rem; margin-bottom: 0.6rem; }}
    .panes label {{ color: #5c6b7a; font-weight: 700; }}
    #show-login:checked ~ .panes label[for="show-login"],
    #show-signup:checked ~ .panes label[for="show-signup"] {{ color: #1b7fbf; border-bottom: 2px solid #1b7fbf; }}
    #show-signup:checked ~ .login, #show-login:checked ~ .signup {{ display: none; }}
    .switch {{ position: absolute; opacity: 0; pointer-events: none; }}
  </style>
</head>
<body>
<main>
{body}
</main>
</body>
</html>
"""
    return page.encode("utf-8")


def _note(text: str, kind: str) -> str:
    if not text:
        return ""
    return f"<p class='note {_h(kind)}'>{_h(text)}</p>"


def _auth_page(notice: str, kind: str) -> bytes:
    body = f"""
<h1>🎵 Music App へようこそ</h1>
{_note(notice, kind)}
<input class="switch" type="radio" name="pane" id="show-login" checked>
<input class="switch" type="radio" name="pane" id="show-signup">
<div class="panes">
  <label for="show-login">ログイン</label>
  <label for="show-signup">新規アカウント作成</label>
</div>
<form class="stack login" method="post" action="/login">
  <label>ユーザーID<input name="username" autocomplete="username" required></label>
  <label>パスワード<input name="password" type="password" autocomplete="current-password" required></label>
  <button type="submit">ログイン</button>
</form>
<form class="stack signup" method="post" action="/signup">
  <label>新しいユーザーID<input name="username" autocomplete="username" required></label>
  <label>新しいパスワード<input name="password" type="password" autocomplete="new-password" required></label>
  <label>パスワード（確認）<input name="confirm" type="password" autocomplete="new-password" required></label>
  <button type="submit">アカウント作成</button>
</form>
"""
    return _layout("music-map", body)


def _profile_page(username: str, notice: str, kind: str) -> bytes:
    genres = "".join(
        f"<label><input type='checkbox' name='genres' value='{_h(name)}'> {_h(name)}</label>"
        for name in GENRES
    )
    genders = "".join(f"<option>{_h(name)}</option>" for name in GENDERS)
    ages = "".join(f"<option>{_h(name)}</option>" for name in AGES)
    body = f"""
<div class="top"><p class="mark">music-map</p>
<form method="post" action="/logout"><button class="ghost" type="submit">ログアウト</button></form></div>
<p class="who">ログイン中: {_h(username)}</p>
<h1>プロフィール設定</h1>
<p class="who">{_h(username)} さん。音楽の提案に使う内容を入れてください。</p>
{_note(notice, kind)}
<form class="stack" method="post" action="/profile">
  <p>好きなジャンルを選んでください。</p>
  <div class="genres">{genres}</div>
  <div class="pair">
    <label>性別<select name="gender"><option value="">選択してください</option>{genders}</select></label>
    <label>年代<select name="age"><option value="">選択してください</option>{ages}</select></label>
  </div>
  <button type="submit">登録してアプリを始める</button>
</form>
"""
    return _layout("music-map", body)


def _place_card(place: dict | None, saved: dict | None) -> str:
    if not place or not place.get("name"):
        return ""
    meta = " · ".join(part for part in (place.get("detail") or "", place.get("address") or "") if part)
    song = str(place.get("song") or "")
    artist = str(place.get("artist") or "")
    song_line = f"<p class='song'>{_h(song)} / {_h(artist)}</p>" if song and artist else ""
    preview = str(place.get("preview") or "")
    audio = f"<audio controls src='{_h(preview)}'></audio>" if preview.startswith("https://") else ""
    action = ""
    if song and artist:
        if saved is None:
            action = "<form method='post' action='/listen'><button name='act' value='keep'>この曲と場所を残す</button></form>"
        elif saved.get("shared"):
            action = f"<form method='post' action='/listen'><input type='hidden' name='id' value='{int(saved['id'])}'><button name='act' value='hide'>友達には非公開に戻す</button></form>"
        else:
            action = f"<form method='post' action='/listen'><input type='hidden' name='id' value='{int(saved['id'])}'><button name='act' value='share'>友達に見せる</button></form>"
    meta_line = f"<p>{_h(meta)}</p>" if meta else ""
    return f"<section class='place'><p class='song'>{_h(place.get('name'))}</p>{meta_line}{song_line}{audio}{action}</section>"


def _song_panel() -> str:
    buttons = []
    for pin in listen_pins():
        label = f"{pin['name']}　{pin['song']} / {pin['artist']}"
        buttons.append(
            f"<form method='post' action='/song'><button name='name' value='{_h(pin['name'])}'>{_h(label)}</button></form>"
        )
    return "<h2>このあたりの曲</h2><p class='who'>場所を押すと、地図がその地点へ移動します。残すと、友達に見せられます。</p><div class='list'>" + "".join(buttons) + "</div>"


def _friends_panel(username: str) -> str:
    pending = []
    for name in incoming_requests(username):
        pending.append(
            "<div class='row'><span>"
            + _h(name)
            + "</span><form method='post' action='/friend'>"
            + f"<input type='hidden' name='name' value='{_h(name)}'>"
            + "<button name='act' value='accept'>承諾</button> "
            + "<button class='ghost' name='act' value='decline'>断る</button></form></div>"
        )
    pending_block = "<p class='who'>届いている申請</p>" + "".join(pending) if pending else ""
    waiting = outgoing_requests(username)
    waiting_line = f"<p class='who'>申請中: {_h('、'.join(waiting))}</p>" if waiting else ""
    names = friend_names(username)
    friends_line = f"<p class='who'>友達: {_h('、'.join(names))}</p>" if names else "<p class='who'>まだ友達はいません。</p>"
    shared = []
    for item in friend_listens(username):
        label = f"{item['username']}　{item['name']}　{item['song']} / {item['artist']}"
        shared.append(
            f"<form method='post' action='/friend-song'><button name='id' value='{int(item['id'])}'>{_h(label)}</button></form>"
        )
    shared_block = "".join(shared) or "<p class='who'>友達が公開した曲は、まだありません。</p>"
    mine = []
    for item in my_listens(username):
        state = "友達に公開中" if item["shared"] else "自分だけ"
        verb = "非公開に戻す" if item["shared"] else "友達に見せる"
        act = "hide" if item["shared"] else "share"
        mine.append(
            f"<p class='who'>{_h(state)} · {_h(item['created_at'])}</p>"
            f"<form method='post' action='/mine'><button name='id' value='{int(item['id'])}'>{_h(item['name'])}　{_h(item['song'])} / {_h(item['artist'])}</button></form>"
            f"<form method='post' action='/listen'><input type='hidden' name='id' value='{int(item['id'])}'><button class='ghost' name='act' value='{act}'>{verb}</button></form>"
        )
    mine_block = "".join(mine) or "<p class='who'>曲のある場所で「この曲と場所を残す」を押すと、ここに出ます。</p>"
    return f"""
<h2>友達</h2>
<p class="who">申請して、相手が承諾した人だけに、公開した曲と場所が見えます。</p>
<form class="stack" method="post" action="/friend">
  <input name="name" placeholder="友達のユーザーID">
  <button name="act" value="request">申請する</button>
</form>
{pending_block}
{waiting_line}
{friends_line}
<h2>友達の曲</h2>
<p class="who">ピンクの点でも地図に出ます。押すと、その場所へ移動します。</p>
<div class="list">{shared_block}</div>
<h2>自分が残した曲</h2>
<div class="list">{mine_block}</div>
"""


def _app_page(username: str, state: dict, notice: str, kind: str) -> bytes:
    focus = state.get("focus") if isinstance(state.get("focus"), dict) else None
    saved = find_listen(username, focus) if focus else None
    center = state.get("center") or list(DEFAULT_CENTER)
    favorites = [
        {"name": item.get("name") or "", "lat": item.get("lat"), "lon": item.get("lon")}
        for item in state.get("history") or []
        if isinstance(item, dict) and item.get("favorite")
    ]
    shares = [
        {
            "username": item["username"],
            "name": item["name"],
            "lat": item["lat"],
            "lon": item["lon"],
            "song": item["song"],
            "artist": item["artist"],
        }
        for item in friend_listens(username)
    ]
    pin = None
    if focus and focus.get("lat") is not None:
        pin = {"name": focus.get("name") or "", "lat": focus["lat"], "lon": focus["lon"]}
    args = {
        "lat": float(center[0]),
        "lon": float(center[1]),
        "zoom": float(state.get("zoom") or DEFAULT_ZOOM),
        "move": int(state.get("move") or 0),
        "pin": pin,
        "favorites": favorites,
        "shares": shares,
        "here": state.get("here"),
        "height": 560,
    }
    payload = json.dumps(args, ensure_ascii=False).replace("<", "\\u003c")
    tab = state.get("tab") if state.get("tab") in TABS else "history"
    panel = ""
    if tab == "song":
        panel = _song_panel()
    elif tab == "friends":
        panel = _friends_panel(username)
    denied = "<p class='who'>位置情報をオンにすると、現在地が表示されます。右下のボタンをもう一度押してください。</p>" if state.get("loc_denied") else ""
    dock = "".join(
        f"<button class='{'on' if key == tab else ''}' name='tab' value='{key}'>{label}</button>"
        for key, label in TABS.items()
    )
    body = f"""
<div class="top"><p class="mark">music-map</p>
<form method="post" action="/logout"><button type="submit">ログアウト</button></form></div>
<p class="who">ログイン中: {_h(username)}</p>
{_note(notice, kind)}
<form class="search" method="post" action="/search">
  <input name="q" placeholder="豊洲、清澄白河、高尾山" aria-label="場所">
  <button type="submit">検索</button>
</form>
<iframe id="map" title="地図" src="/map/index.html"></iframe>
{denied}
{panel}
{_place_card(focus, saved)}
<form class="dock" method="post" action="/tab">{dock}</form>
<script type="application/json" id="map-args">{payload}</script>
<script>
const frame = document.getElementById("map");
const args = JSON.parse(document.getElementById("map-args").textContent);
function showMap() {{
  frame.contentWindow.postMessage({{ type: "streamlit:render", args: args }}, "*");
}}
frame.addEventListener("load", showMap);
window.addEventListener("message", (event) => {{
  if (event.source !== frame.contentWindow) return;
  const data = event.data || {{}};
  if (data.type !== "streamlit:setComponentValue") return;
  const value = data.value || {{}};
  const body = new URLSearchParams();
  ["id", "name", "lat", "lon", "kind", "subclass", "layer"].forEach((key) => body.set(key, value[key] == null ? "" : String(value[key])));
  fetch("/pick", {{ method: "POST", headers: {{ "Content-Type": "application/x-www-form-urlencoded" }}, body }})
    .then(() => location.reload());
}});
</script>
"""
    return _layout("music-map", body)


class App(BaseHTTPRequestHandler):
    server_version = "musiz-map"

    def _secure(self) -> bool:
        return self.headers.get("X-Forwarded-Proto", "http") == "https"

    def _user(self) -> str | None:
        header = self.headers.get("Cookie", "")
        token = ""
        for part in header.split(";"):
            name, _, value = part.strip().partition("=")
            if name == "musiz":
                token = value
        return _open_seal(token)

    def _query(self) -> dict[str, str]:
        parsed = parse_qs(urlparse(self.path).query, keep_blank_values=True)
        return {key: values[-1] for key, values in parsed.items()}

    def _form(self) -> dict[str, list[str]]:
        length = int(self.headers.get("Content-Length") or 0)
        if length < 0 or length > 100_000:
            return {}
        raw = self.rfile.read(length).decode("utf-8", "replace")
        return parse_qs(raw, keep_blank_values=True)

    def _send(self, body: bytes, status: int = 200, content_type: str = "text/html; charset=utf-8", cookie: str | None = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if cookie:
            self.send_header("Set-Cookie", cookie)
        self.end_headers()
        self.wfile.write(body)

    def _redirect(self, location: str, cookie: str | None = None) -> None:
        self.send_response(303)
        self.send_header("Location", location)
        self.send_header("Content-Length", "0")
        if cookie:
            self.send_header("Set-Cookie", cookie)
        self.end_headers()

    def _go(self, location: str, notice: str = "", kind: str = "info") -> None:
        if notice:
            location = f"{location}?notice={quote(notice)}&kind={quote(kind)}"
        self._redirect(location)

    def _notice(self) -> tuple[str, str]:
        query = self._query()
        kind = query.get("kind") or "info"
        if kind not in {"info", "error", "ok"}:
            kind = "info"
        return query.get("notice") or "", kind

    def do_GET(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        if path == "/healthz":
            self._send(b"ok", content_type="text/plain; charset=utf-8")
            return
        if path == "/map/index.html":
            self._send(MAP_FILE.read_bytes(), content_type="text/html; charset=utf-8")
            return
        user = self._user()
        notice, kind = self._notice()
        if path == "/profile":
            if not user:
                self._redirect("/")
                return
            self._send(_profile_page(user, notice, kind))
            return
        if path not in {"/", "/app"}:
            self._send(b"not found", 404, "text/plain; charset=utf-8")
            return
        if not user:
            self._send(_auth_page(notice, kind))
            return
        if get_user_profile(user) is None:
            self._redirect("/profile" if not notice else f"/profile?notice={quote(notice)}&kind={quote(kind)}")
            return
        query = self._query()
        if query.get("goto") == "1" or query.get("loc") == "denied":
            self._take_location(user)
            self._redirect("/app")
            return
        self._send(_app_page(user, _load_state(user), notice, kind))

    def _take_location(self, user: str) -> dict:
        state = _load_state(user)
        query = self._query()
        if query.get("loc") == "denied":
            state["loc_denied"] = True
            state["here"] = None
            _save_state(user, state)
        if query.get("goto") == "1":
            try:
                lat = float(query.get("lat") or "")
                lon = float(query.get("lon") or "")
            except ValueError:
                lat = lon = None
            if lat is not None and -90 <= lat <= 90 and -180 <= lon <= 180:
                state["here"] = {"lat": lat, "lon": lon}
                state["center"] = [lat, lon]
                state["zoom"] = 16.0
                state["move"] = int(state.get("move") or 0) + 1
                state["loc_denied"] = False
                _save_state(user, state)
        return state

    def do_POST(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        form = self._form()
        user = self._user()
        secure = self._secure()
        if path == "/signup":
            self._signup(form)
            return
        if path == "/login":
            self._login(form, secure)
            return
        if path == "/logout":
            self._redirect("/", _cookie("", secure, clear=True))
            return
        if not user:
            self._redirect("/")
            return
        if path == "/profile":
            self._profile(user, form)
            return
        if get_user_profile(user) is None:
            self._redirect("/profile")
            return
        state = _load_state(user)
        if path == "/search":
            self._search(user, state, (form.get("q") or [""])[-1])
            return
        if path == "/pick":
            self._pick(user, state, form)
            return
        if path == "/tab":
            tab = (form.get("tab") or ["history"])[-1]
            state["tab"] = tab if tab in TABS else "history"
            _save_state(user, state)
            self._redirect("/app")
            return
        if path == "/song":
            self._song(user, state, (form.get("name") or [""])[-1])
            return
        if path == "/listen":
            self._listen(user, state, form)
            return
        if path == "/friend":
            self._friend(user, form)
            return
        if path == "/friend-song":
            self._friend_song(user, state, (form.get("id") or [""])[-1])
            return
        if path == "/mine":
            self._mine(user, state, (form.get("id") or [""])[-1])
            return
        self._send(b"not found", 404, "text/plain; charset=utf-8")

    def _signup(self, form: dict[str, list[str]]) -> None:
        username = (form.get("username") or [""])[-1].strip()
        password = (form.get("password") or [""])[-1]
        confirm = (form.get("confirm") or [""])[-1]
        if not username or not password:
            self._go("/", "IDとパスワードを入力してください。", "error")
            return
        if password != confirm:
            self._go("/", "パスワードが一致しません。", "error")
            return
        if create_user(username, password):
            self._go("/", "アカウントを作成しました。ログインタブから入ってください。", "ok")
            return
        self._go("/", "そのユーザーIDは既に使われています。", "error")

    def _login(self, form: dict[str, list[str]], secure: bool) -> None:
        username = (form.get("username") or [""])[-1].strip()
        password = (form.get("password") or [""])[-1]
        if not verify_user(username, password):
            self._go("/", "ユーザーIDまたはパスワードが間違っています。", "error")
            return
        target = "/app" if get_user_profile(username) else "/profile"
        self._redirect(target, _cookie(_seal(username), secure))

    def _profile(self, user: str, form: dict[str, list[str]]) -> None:
        gender = (form.get("gender") or [""])[-1]
        age = (form.get("age") or [""])[-1]
        genres = [name for name in GENRES if name in set(form.get("genres") or [])]
        if gender not in GENDERS or age not in AGES:
            self._go("/profile", "性別と年代を選択してください。", "error")
            return
        if not genres:
            self._go("/profile", "好きなジャンルを1つ以上選んでください。", "error")
            return
        update_user_profile(user, gender, age, genres)
        self._redirect("/app")

    def _search(self, user: str, state: dict, query: str) -> None:
        if not query.strip():
            self._redirect("/app")
            return
        try:
            found = search_place(query)
        except PlaceLookupError:
            self._go("/app", "場所を確認できませんでした。しばらくしてからもう一度検索してください。", "info")
            return
        if found is None:
            self._go("/app", "その場所は見つかりませんでした。", "info")
            return
        _focus(state, found, remember=True)
        _save_state(user, state)
        self._redirect("/app")

    def _pick(self, user: str, state: dict, form: dict[str, list[str]]) -> None:
        def value(key: str) -> str:
            return (form.get(key) or [""])[-1]

        place = place_from_label(
            {
                "name": value("name"),
                "lat": value("lat"),
                "lon": value("lon"),
                "kind": value("kind"),
                "subclass": value("subclass"),
                "layer": value("layer"),
            }
        )
        if place is not None:
            _focus(state, place, remember=True)
            _save_state(user, state)
        self._send(b"ok", content_type="text/plain; charset=utf-8")

    def _song(self, user: str, state: dict, name: str) -> None:
        pin = next((item for item in listen_pins() if item["name"] == name), None)
        if pin is None:
            self._redirect("/app")
            return
        chosen = {
            "name": pin["name"],
            "kind": pin["kind"],
            "song": pin["song"],
            "artist": pin["artist"],
            "lat": pin["lat"],
            "lon": pin["lon"],
            "preview": fetch_preview(pin["song"], pin["artist"]) or "",
        }
        _focus(state, chosen, remember=True)
        state["tab"] = "song"
        _save_state(user, state)
        self._redirect("/app")

    def _listen(self, user: str, state: dict, form: dict[str, list[str]]) -> None:
        act = (form.get("act") or [""])[-1]
        focus = state.get("focus") if isinstance(state.get("focus"), dict) else None
        if act == "keep":
            if focus is None or save_listen(user, focus) is None:
                self._go("/app", "この曲は残せませんでした。", "error")
                return
            self._redirect("/app")
            return
        try:
            listen_id = int((form.get("id") or ["0"])[-1])
        except ValueError:
            self._redirect("/app")
            return
        if act in {"share", "hide"}:
            share_listen(user, listen_id, act == "share")
        self._redirect("/app")

    def _friend(self, user: str, form: dict[str, list[str]]) -> None:
        name = (form.get("name") or [""])[-1].strip()
        act = (form.get("act") or ["request"])[-1]
        if act == "accept":
            accept_friend(user, name)
            self._redirect("/app")
            return
        if act == "decline":
            decline_friend(user, name)
            self._redirect("/app")
            return
        if not name:
            self._go("/app", "ユーザーIDを入力してください。", "error")
            return
        result = request_friend(user, name)
        if result == "sent":
            self._go("/app", f"{name} さんに申請を送りました。", "ok")
            return
        if result == "accepted":
            self._go("/app", f"{name} さんと友達になりました。", "ok")
            return
        if result == "already":
            self._go("/app", "すでに申請済みか、友達です。", "info")
            return
        if result == "self":
            self._go("/app", "自分自身には申請できません。", "error")
            return
        self._go("/app", "そのユーザーIDは見つかりません。", "error")

    def _friend_song(self, user: str, state: dict, raw_id: str) -> None:
        try:
            listen_id = int(raw_id)
        except ValueError:
            self._redirect("/app")
            return
        item = next((row for row in friend_listens(user) if int(row["id"]) == listen_id), None)
        if item is not None:
            _focus(state, item, remember=False)
            state["tab"] = "friends"
            _save_state(user, state)
        self._redirect("/app")

    def _mine(self, user: str, state: dict, raw_id: str) -> None:
        try:
            listen_id = int(raw_id)
        except ValueError:
            self._redirect("/app")
            return
        item = next((row for row in my_listens(user) if int(row["id"]) == listen_id), None)
        if item is not None:
            _focus(state, item, remember=False)
            state["tab"] = "friends"
            _save_state(user, state)
        self._redirect("/app")

    def log_message(self, fmt: str, *args) -> None:
        print(f"[musiz] {self.address_string()} {fmt % args}")


def main() -> None:
    login.init_db()
    _ensure_state()
    port = int(os.environ.get("PORT", "8080"))
    server = ThreadingHTTPServer(("0.0.0.0", port), App)
    print(f"music-map http://127.0.0.1:{port}")
    server.serve_forever()


if __name__ == "__main__":
    main()
