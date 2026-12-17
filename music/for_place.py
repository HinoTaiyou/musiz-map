# 担当：音楽×地図の接続
# このファイルの役割：地図で押した場所から、おすすめの曲を選ぶ「つなぎ役」。
#   画面（Streamlit でも Flask でも）からは recommend_for_place() を1回呼ぶだけでよい。
#
#   流れ：
#     1. 地図の分類（kind / subclass / layer）→ 場所の種類（place_kind.py）
#     2. 時間帯（その場所の日の出・日の入りから。sun.py）、月・季節（日本時間）、
#        天気（今の時刻なら Open-Meteo。過去・未来の日時や失敗したときは「不明」）をそろえる
#     3. これまでの評価があれば受け取り、推薦（recommender.py）を呼ぶ
#     4. 各曲に、いろいろな音楽アプリへのリンクと再生用の情報（links.py）を付ける
#
#   使い方（檜野/app.py の例）：
#     from music.for_place import recommend_for_place
#     result = recommend_for_place(picked)   # picked は地図から返ってきた辞書
#     for song in result["songs"]: ...

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from music import recommender, sun, weather
from music.links import build_links, build_players, load_song_links
from music.place_kind import to_place_type

JAPAN = ZoneInfo("Asia/Tokyo")

# 指定された日時が「今」からこれ以上ずれていたら、今の天気は使わない（過去・未来を試しているため）
LIVE_WEATHER_WINDOW = timedelta(hours=3)


class PlaceError(ValueError):
    """地図から受け取った場所の情報がおかしいときに出すエラー。"""
    pass


def read_place(place):
    """
    何をする関数か：地図から受け取った場所の辞書を確認し、使う値だけを取り出す。
    引数：place … {"name", "lat", "lon"（または "lng"）, "kind", "subclass", "layer"} を持つ辞書
    戻り値：{"name", "lat", "lon", "kind", "subclass", "layer"} の辞書
    """
    if not isinstance(place, dict):
        raise PlaceError("場所は辞書で渡してください")
    try:
        lat = float(place["lat"])
        lon = float(place["lon"] if "lon" in place else place["lng"])
    except (KeyError, TypeError, ValueError):
        raise PlaceError("lat（緯度）と lon（経度）を数値で指定してください")
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise PlaceError("緯度・経度の範囲が正しくありません")

    return {
        "name": str(place.get("name") or "").strip() or "この場所",
        "lat": lat,
        "lon": lon,
        "kind": str(place.get("kind") or ""),
        "subclass": str(place.get("subclass") or ""),
        "layer": str(place.get("layer") or ""),
    }


def is_live(now):
    """
    何をする関数か：指定された日時が「今」とみなせるか（今の天気を使ってよいか）を調べる。
    引数：now … 日時（時差情報が無ければ日本時間とみなす）
    戻り値：True / False
    """
    if now.tzinfo is None:
        now = now.replace(tzinfo=JAPAN)
    return abs(datetime.now(JAPAN) - now) <= LIVE_WEATHER_WINDOW


def build_situation(place, now=None, get_weather=None, rules=None):
    """
    何をする関数か：推薦に使う「状況」（場所の種類・天気・時間帯・月・季節・場所）を作る。
    引数：
        place       … read_place() の戻り値
        now         … 判定に使う日時（省略すると今の日本時間。テストで固定したいときに指定する）
        get_weather … 天気を調べる関数。省略すると、now が「今」なら Open-Meteo で調べ、
                      過去・未来の日時なら天気は不明（None）にする。テストで差し替えるときは常にこれを使う
        rules       … recommender.load_rules() の戻り値（月 → 季節 の対応に使う）
    戻り値：{"place_type", "weather", "time_of_day", "sunrise", "sunset", "month", "season",
             "place_name", "lat", "lon"} の辞書。weather は分からなければ None
    """
    if now is None:
        now = datetime.now(JAPAN)
    if get_weather is None and is_live(now):
        get_weather = weather.get_weather

    weather_label = weather.DEFAULT_WEATHER
    if get_weather is not None:
        try:
            weather_label = get_weather(place["lat"], place["lon"])
        except Exception as e:
            print("天気の取得に失敗したため、天気は不明として扱います：", e)

    time_label, sunrise, sunset = sun.time_of_day(place["lat"], place["lon"], now)

    return {
        "place_type": to_place_type(place["kind"], place["subclass"], place["layer"], place["name"]),
        "weather": weather_label,
        "time_of_day": time_label,
        "sunrise": sunrise.strftime("%H:%M") if sunrise else None,
        "sunset": sunset.strftime("%H:%M") if sunset else None,
        "month": now.month,
        "day": now.day,
        "date": now.strftime("%Y-%m-%d"),
        "season": recommender.season_of(now.month, rules),
        "place_name": place["name"],
        "lat": place["lat"],
        "lon": place["lon"],
    }


def recommend_for_place(place, feedback_scores=None, now=None, get_weather=None, song_links=None, count=None, genres=None):
    """
    何をする関数か：地図で押した場所に合う曲を選ぶ。画面から呼ぶ入口。
    引数：
        place           … 地図から返ってきた場所の辞書（read_place() を参照）
        feedback_scores … {曲のID: 評価点}（いいね・合わない。無ければ省略）
        now         … 日時（省略すると今の日本時間）。検証のときに別の季節・時刻を指定する
        get_weather … 天気を調べる関数。検証のときに天気を固定する（例：lambda lat, lon: "雨"）
        count       … 返す曲の数（省略すると5曲。検証のときに増やせる）
        song_links  … テスト用。普段は省略する
        genres      … 好きなジャンルのリスト（例：["J-POP", "ロック"]）。省略するとジャンルは見ない
    戻り値：
        {
          "place":   {"name", "lat", "lon"},
          "context": {"place_type", "weather", "time_of_day", "sunrise", "sunset", "month", "season",
                      "place_name", "lat", "lon"},
          "moods":   [{"tag", "score"}, ...],
          "songs":   [{"id", "title", "artist", "moods", "score", "reason",
                       "links": [{"service", "label", "url", "direct"}, ...],
                       "players": {"youtube_embed", "spotify_embed", "apple_preview"}}, ...]
        }
    """
    checked = read_place(place)
    rules = recommender.load_rules()
    situation = build_situation(checked, now=now, get_weather=get_weather, rules=rules)
    result = recommender.recommend(situation, feedback_scores or {}, rules=rules, count=count or recommender.MAX_SONGS, genres=genres)

    if song_links is None:
        song_links = load_song_links()

    songs = []
    for song in result["songs"]:
        item = dict(song)
        item["links"] = build_links(song, song_links)
        item["players"] = build_players(song, song_links)
        songs.append(item)

    return {
        "place": {"name": checked["name"], "lat": checked["lat"], "lon": checked["lon"]},
        "context": situation,
        "moods": result["moods"],
        "songs": songs,
    }
