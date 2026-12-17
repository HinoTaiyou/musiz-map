# 担当：音楽×地図の接続
# このファイルの役割：1曲について、YouTube Music・Apple Music・Spotify で聴くためのリンクを作る。
#   - 曲ごとのページが分かっているアプリ … その曲のページへ直接リンク（direct = True）
#   - 分かっていないアプリ             … 「曲名 アーティスト名」で検索した結果のページへリンク（direct = False）
#   なので、どのアプリでも必ずリンクが出る。キー（API の登録）は不要。
#
#   曲のページの情報は2か所から集める：
#     data/songs.csv      … youtube_id（YouTube Music は YouTube と同じ動画IDを使う）
#     data/song_links.csv … Spotify・Apple Music の曲ページの URL（空欄でもよい）
#   song_links.csv の Apple Music は fill_links.py で自動で埋められる。

import csv
import os
import re
from urllib.parse import quote, quote_plus

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LINKS_PATH = os.path.join(BASE_DIR, "data", "song_links.csv")

# 対応しているアプリの一覧。上から順に画面に並ぶ
#   key        … song_links.csv の列名（YouTube 系は songs.csv の youtube_id を使う）
#   label      … 画面に出す名前
#   search_url … 検索ページの URL。{q} に「曲名 アーティスト名」が入る
# TODO: アプリを増やすときはここに1行足し、song_links.csv の列（LINK_COLUMNS）も足す（検索 URL が実際に開けるか確認してから）
SERVICES = [
    {"key": "youtube_music", "label": "YouTube Music", "search_url": "https://music.youtube.com/search?q={q}"},
    {"key": "apple_music", "label": "Apple Music", "search_url": "https://music.apple.com/jp/search?term={q}"},
    {"key": "spotify", "label": "Spotify", "search_url": "https://open.spotify.com/search/{q_path}"},
]

# song_links.csv の列（id の後ろ）。apple_preview は Apple Music の30秒試聴の音声ファイル
LINK_COLUMNS = ["spotify", "apple_music", "apple_preview"]


def load_song_links(path=LINKS_PATH):
    """
    何をする関数か：song_links.csv を読み込む。「#」で始まる行はコメントとして読み飛ばす。
    引数：path … ファイルの場所（省略すると data/song_links.csv）
    戻り値：{曲のID: {列名: URL}} の辞書。ファイルが無ければ空の辞書
    """
    if not os.path.exists(path):
        return {}

    lines = []
    with open(path, encoding="utf-8-sig", newline="") as f:
        for line in f:
            if line.strip() == "" or line.startswith("#"):
                continue
            lines.append(line)

    links = {}
    for row in csv.DictReader(lines):
        song_id = (row.get("id") or "").strip()
        if song_id == "":
            continue
        links[song_id] = {}
        for column in LINK_COLUMNS:
            value = (row.get(column) or "").strip()
            if value != "":
                links[song_id][column] = value
    return links


def save_song_links(links, song_ids, path=LINKS_PATH):
    """
    何をする関数か：song_links.csv を書き出す（fill_links.py から使う）。
    引数：
        links    … load_song_links() と同じ形の辞書
        song_ids … 書き出す曲のIDの順番（songs.csv の順にそろえる）
        path     … ファイルの場所
    戻り値：なし
    """
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write("# 担当：音楽×地図の接続　このファイルの役割：各音楽アプリの曲ページの URL。空欄なら検索ページへのリンクになる。music/README.md を参照\n")
        writer = csv.writer(f)
        writer.writerow(["id"] + LINK_COLUMNS)
        for song_id in song_ids:
            row = links.get(song_id, {})
            writer.writerow([song_id] + [row.get(column, "") for column in LINK_COLUMNS])


def make_query(song):
    """
    何をする関数か：検索に使う文字列「曲名 アーティスト名」を作る。
    引数：song … 曲の辞書（"title" と "artist" を持つ）
    戻り値：文字列（例："マリーゴールド あいみょん"）
    """
    return (song.get("title", "") + " " + song.get("artist", "")).strip()


def spotify_track_id(url):
    """
    何をする関数か：Spotify の曲の URL から曲のIDを取り出す（埋め込み再生に使う）。
    引数：url … 例："https://open.spotify.com/track/4uLU6hMCjMI75M1A2tKUQC"
    戻り値：曲のID（文字列）。曲の URL でなければ None
    """
    match = re.search(r"open\.spotify\.com/(?:intl-[a-z]+/)?track/([A-Za-z0-9]+)", url or "")
    if match:
        return match.group(1)
    return None


def build_links(song, song_links=None):
    """
    何をする関数か：1曲について、全アプリ分のリンクを作る。
    引数：
        song       … 曲の辞書（recommender.load_songs() の1件。"id", "title", "artist", "youtube_id" を使う）
        song_links … load_song_links() の戻り値（省略すると読み込む）
    戻り値：[{"service": "spotify", "label": "Spotify", "url": "...", "direct": True}, ...] のリスト
    """
    if song_links is None:
        song_links = load_song_links()

    known = dict(song_links.get(song.get("id", ""), {}))
    youtube_id = (song.get("youtube_id") or "").strip()
    if youtube_id != "":
        known.setdefault("youtube_music", "https://music.youtube.com/watch?v=" + youtube_id)

    query = make_query(song)
    result = []
    for service in SERVICES:
        url = known.get(service["key"])
        direct = url is not None
        if not direct:
            url = service["search_url"].format(q=quote_plus(query), q_path=quote(query, safe=""))
        result.append({"service": service["key"], "label": service["label"], "url": url, "direct": direct})
    return result


def build_players(song, song_links=None):
    """
    何をする関数か：画面の中でそのまま再生するための情報を作る。
    引数：song, song_links … build_links() と同じ
    戻り値：{"youtube_embed": URL か None, "spotify_embed": URL か None, "apple_preview": URL か None}
            youtube_embed / spotify_embed は iframe の src に、apple_preview は audio の src に使う
            （YouTube Music の曲は YouTube と同じ動画なので、画面の中では YouTube の埋め込みで再生する）
    """
    if song_links is None:
        song_links = load_song_links()
    known = song_links.get(song.get("id", ""), {})

    youtube_id = (song.get("youtube_id") or "").strip()
    track_id = spotify_track_id(known.get("spotify", ""))
    return {
        "youtube_embed": "https://www.youtube.com/embed/" + youtube_id if youtube_id else None,
        "spotify_embed": "https://open.spotify.com/embed/track/" + track_id if track_id else None,
        "apple_preview": known.get("apple_preview"),
    }
