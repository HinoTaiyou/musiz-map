# 担当：C2（soundspot から移植）／Open-Meteo との接続：音楽×地図の接続
# このファイルの役割：緯度・経度から現在の天気を調べ、"晴れ" / "雨" / "雪" / "曇り" のどれかで返す。
#   Open-Meteo（無料・キー不要の天気 API）を使う。失敗したら例外を出し、呼ぶ側（for_place.py）が「天気不明」として扱う。
#   ここで返す文字列は data/rules.json の "weather" の名前と一致させること。

import json
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen

# 返してよい天気の一覧（rules.json の "weather" と同じ）
WEATHER_LABELS = ["晴れ", "雨", "雪", "曇り"]

# 天気が分からないときの値（推薦では天気の加点をしない）
DEFAULT_WEATHER = None

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"
TIMEOUT_SECONDS = 3

# 同じ場所の天気を何度も聞きに行かないよう、10分間は覚えておく
CACHE_SECONDS = 600
_cache = {}


def fetch_json(url):
    """
    何をする関数か：URL を開いて、返ってきた JSON を辞書にする。
    引数：url … 開く URL
    戻り値：辞書
    """
    request = Request(url, headers={"User-Agent": "music-playlist-student-app"})
    with urlopen(request, timeout=TIMEOUT_SECONDS) as response:
        return json.loads(response.read().decode("utf-8"))


def get_weather(lat, lng, fetch=fetch_json, now=None):
    """
    何をする関数か：指定した場所の現在の天気を調べる。
    引数：
        lat … 緯度、lng … 経度
        fetch … JSON を取りに行く関数（テストで差し替える）
        now   … 今の時刻（秒。テストで差し替える）
    戻り値："晴れ" / "雨" / "雪" / "曇り" のどれか（文字列）。失敗したら例外を出す
    """
    if now is None:
        now = time.time()
    # 約1km 単位で同じ場所とみなす
    key = (round(float(lat), 2), round(float(lng), 2))
    cached = _cache.get(key)
    if cached and now - cached[0] < CACHE_SECONDS:
        return cached[1]

    url = OPEN_METEO_URL + "?" + urlencode({"latitude": key[0], "longitude": key[1], "current": "weather_code"})
    code = fetch(url)["current"]["weather_code"]
    label = convert_weather_code(int(code))
    _cache[key] = (now, label)
    return label


def convert_weather_code(code):
    """
    何をする関数か：Open-Meteo の天気コード（WMO コード、数値）を日本語の天気に変換する。
    引数：code … 天気コード（例：0、61）
    戻り値："晴れ" / "雨" / "雪" / "曇り" のどれか
    """
    if code in (0, 1):
        return "晴れ"
    if code in (2, 3, 45, 48):
        return "曇り"
    if 51 <= code <= 67 or 80 <= code <= 82 or 95 <= code <= 99:
        return "雨"
    if 71 <= code <= 77 or code in (85, 86):
        return "雪"
    return "曇り"
