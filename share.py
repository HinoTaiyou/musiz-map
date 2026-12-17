"""残した曲と、友達への公開。

場所に song と artist があれば残せる。
場所や天気から曲を選ぶ処理は、別の変更で後から入る。
"""

from __future__ import annotations

import sqlite3
from datetime import datetime
from typing import Any


def init_share_db() -> None:
    with _connect() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS listens (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL,
                name TEXT NOT NULL,
                lat REAL NOT NULL,
                lon REAL NOT NULL,
                kind TEXT,
                song TEXT NOT NULL,
                artist TEXT NOT NULL,
                preview TEXT,
                shared INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS friends (
                requester TEXT NOT NULL,
                addressee TEXT NOT NULL,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL,
                PRIMARY KEY (requester, addressee)
            )
            """
        )


def _connect() -> sqlite3.Connection:
    import login

    conn = sqlite3.connect(login.DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def save_listen(username: str, place: dict[str, Any]) -> dict[str, Any] | None:
    """同じ曲・同じ地点が既にあれば、それを返す。"""
    song = str(place.get("song") or "").strip()
    artist = str(place.get("artist") or "").strip()
    name = str(place.get("name") or "").strip()
    try:
        lat = float(place["lat"])
        lon = float(place["lon"])
    except (KeyError, TypeError, ValueError):
        return None
    if not username or not song or not artist or not name:
        return None
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None
    found = find_listen(username, place)
    if found is not None:
        return found
    kind = str(place.get("kind") or place.get("detail") or "")
    preview = str(place.get("preview") or "")
    with _connect() as conn:
        cursor = conn.execute(
            """
            INSERT INTO listens
                (username, name, lat, lon, kind, song, artist, preview, shared, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
            """,
            (username, name, lat, lon, kind, song, artist, preview, _now()),
        )
        listen_id = int(cursor.lastrowid)
    return _one(username, listen_id)


def find_listen(username: str, place: dict[str, Any]) -> dict[str, Any] | None:
    song = str(place.get("song") or "").strip()
    artist = str(place.get("artist") or "").strip()
    if not username or not song or not artist:
        return None
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT * FROM listens
            WHERE username = ? AND song = ? AND artist = ?
            ORDER BY id DESC
            """,
            (username, song, artist),
        ).fetchall()
    for row in rows:
        item = _listen(row)
        if _near(item, place):
            return item
    return None


def share_listen(username: str, listen_id: int, shared: bool) -> bool:
    with _connect() as conn:
        cursor = conn.execute(
            "UPDATE listens SET shared = ? WHERE id = ? AND username = ?",
            (1 if shared else 0, int(listen_id), username),
        )
        return cursor.rowcount == 1


def my_listens(username: str) -> list[dict[str, Any]]:
    with _connect() as conn:
        rows = conn.execute(
            "SELECT * FROM listens WHERE username = ? ORDER BY id DESC",
            (username,),
        ).fetchall()
    return [_listen(row) for row in rows]


def request_friend(requester: str, addressee: str) -> str:
    """sent / accepted / already / missing / self。"""
    requester = requester.strip()
    addressee = addressee.strip()
    if not requester or requester == addressee:
        return "self"
    if not _user_exists(addressee):
        return "missing"
    pair = _friend_row(requester, addressee)
    if pair is None:
        with _connect() as conn:
            conn.execute(
                """
                INSERT INTO friends (requester, addressee, status, created_at)
                VALUES (?, ?, 'pending', ?)
                """,
                (requester, addressee, _now()),
            )
        return "sent"
    if pair["status"] == "accepted":
        return "already"
    if pair["requester"] == requester:
        return "already"
    with _connect() as conn:
        conn.execute(
            """
            UPDATE friends SET status = 'accepted'
            WHERE requester = ? AND addressee = ?
            """,
            (pair["requester"], pair["addressee"]),
        )
    return "accepted"


def incoming_requests(username: str) -> list[str]:
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT requester FROM friends
            WHERE addressee = ? AND status = 'pending'
            ORDER BY created_at, requester
            """,
            (username,),
        ).fetchall()
    return [str(row["requester"]) for row in rows]


def outgoing_requests(username: str) -> list[str]:
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT addressee FROM friends
            WHERE requester = ? AND status = 'pending'
            ORDER BY created_at, addressee
            """,
            (username,),
        ).fetchall()
    return [str(row["addressee"]) for row in rows]


def accept_friend(username: str, requester: str) -> bool:
    with _connect() as conn:
        cursor = conn.execute(
            """
            UPDATE friends SET status = 'accepted'
            WHERE addressee = ? AND requester = ? AND status = 'pending'
            """,
            (username, requester),
        )
        return cursor.rowcount == 1


def decline_friend(username: str, requester: str) -> bool:
    with _connect() as conn:
        cursor = conn.execute(
            """
            DELETE FROM friends
            WHERE addressee = ? AND requester = ? AND status = 'pending'
            """,
            (username, requester),
        )
        return cursor.rowcount == 1


def remove_friend(username: str, other: str) -> bool:
    """友達関係を消す。申請中の列は残す。"""
    username = username.strip()
    other = other.strip()
    if not username or not other or username == other:
        return False
    with _connect() as conn:
        cursor = conn.execute(
            """
            DELETE FROM friends
            WHERE status = 'accepted'
              AND ((requester = ? AND addressee = ?) OR (requester = ? AND addressee = ?))
            """,
            (username, other, other, username),
        )
        return cursor.rowcount == 1


def friend_names(username: str) -> list[str]:
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT CASE WHEN requester = ? THEN addressee ELSE requester END AS name
            FROM friends
            WHERE status = 'accepted' AND (requester = ? OR addressee = ?)
            ORDER BY name
            """,
            (username, username, username),
        ).fetchall()
    return [str(row["name"]) for row in rows]


def friend_listens(username: str) -> list[dict[str, Any]]:
    """友達が公開した曲だけ。年齢や性別は含めない。"""
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT listens.* FROM listens
            JOIN friends
              ON friends.status = 'accepted'
             AND (
                    (friends.requester = ? AND friends.addressee = listens.username)
                 OR (friends.addressee = ? AND friends.requester = listens.username)
             )
            WHERE listens.shared = 1
            ORDER BY listens.id DESC
            """,
            (username, username),
        ).fetchall()
    return [_listen(row) for row in rows]


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def _user_exists(username: str) -> bool:
    with _connect() as conn:
        row = conn.execute("SELECT 1 FROM users WHERE username = ?", (username,)).fetchone()
    return row is not None


def _friend_row(left: str, right: str) -> sqlite3.Row | None:
    with _connect() as conn:
        return conn.execute(
            """
            SELECT requester, addressee, status FROM friends
            WHERE (requester = ? AND addressee = ?)
               OR (requester = ? AND addressee = ?)
            """,
            (left, right, right, left),
        ).fetchone()


def _one(username: str, listen_id: int) -> dict[str, Any] | None:
    with _connect() as conn:
        row = conn.execute(
            "SELECT * FROM listens WHERE id = ? AND username = ?",
            (listen_id, username),
        ).fetchone()
    return _listen(row) if row is not None else None


def _listen(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": int(row["id"]),
        "username": str(row["username"]),
        "name": str(row["name"]),
        "lat": float(row["lat"]),
        "lon": float(row["lon"]),
        "kind": str(row["kind"] or ""),
        "song": str(row["song"]),
        "artist": str(row["artist"]),
        "preview": str(row["preview"] or ""),
        "shared": bool(row["shared"]),
        "created_at": str(row["created_at"]),
    }


def _near(left: dict[str, Any], right: dict[str, Any]) -> bool:
    try:
        return abs(float(left["lat"]) - float(right["lat"])) < 0.0001 and abs(float(left["lon"]) - float(right["lon"])) < 0.0001
    except (KeyError, TypeError, ValueError):
        return False
