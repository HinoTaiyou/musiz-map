# 担当：音楽×地図の接続
# このファイルの役割：曲の「ゆかりの地」（湘南、丸の内 など）の場所を読み込み、
#   地図で押した場所がゆかりの地にどれだけ近いかを調べる。
#   ゆかりの地の一覧は data/landmarks.csv。曲の側は songs.csv の places 列に名前を書く。

import csv
import math
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LANDMARKS_PATH = os.path.join(BASE_DIR, "data", "landmarks.csv")

EARTH_RADIUS_KM = 6371.0


def load_landmarks(path=LANDMARKS_PATH):
    """
    何をする関数か：landmarks.csv を読み込む。「#」で始まる行はコメントとして読み飛ばす。
    引数：path … ファイルの場所（省略すると data/landmarks.csv）
    戻り値：{名前: {"lat", "lon", "radius_km"}} の辞書
    """
    lines = []
    with open(path, encoding="utf-8-sig", newline="") as f:
        for line in f:
            if line.strip() == "" or line.startswith("#"):
                continue
            lines.append(line)

    landmarks = {}
    for row in csv.DictReader(lines):
        name = (row.get("name") or "").strip()
        if name == "":
            continue
        landmarks[name] = {
            "lat": float(row["lat"]),
            "lon": float(row["lon"]),
            "radius_km": float(row["radius_km"]),
        }
    return landmarks


def distance_km(lat1, lon1, lat2, lon2):
    """
    何をする関数か：2つの地点の距離（km）を計算する（地球を球とみなす「ハバーサインの公式」）。
    引数：緯度・経度を2地点分
    戻り値：距離（km）
    """
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(a))


def closeness(lat, lon, landmark):
    """
    何をする関数か：押した場所が、ゆかりの地の範囲にどれだけ入っているかを 0〜1 で返す。
    引数：lat, lon … 押した場所、landmark … load_landmarks() の1件
    戻り値：範囲（radius_km）の中なら 1。そこから離れるほど少しずつ下がり、範囲の2倍の距離で 0 になる
    """
    d = distance_km(lat, lon, landmark["lat"], landmark["lon"])
    radius = landmark["radius_km"]
    if d <= radius:
        return 1.0
    if d >= radius * 2:
        return 0.0
    return round(1.0 - (d - radius) / radius, 2)


def best_place(lat, lon, place_names, landmarks):
    """
    何をする関数か：曲のゆかりの地のうち、押した場所に一番近いものを選ぶ。
    引数：
        lat, lon    … 押した場所
        place_names … 曲のゆかりの地の名前のリスト（例：["湘南", "茅ヶ崎"]）
        landmarks   … load_landmarks() の戻り値
    戻り値：(名前, 0〜1 の近さ)。どこにも近くなければ (None, 0.0)。
            近さが同じなら、範囲の狭い（より具体的な）地名を選ぶ（例：「湘南」より「鎌倉」）
    """
    best_name = None
    best_key = (0.0, 0.0)
    for name in place_names:
        landmark = landmarks.get(name)
        if landmark is None:
            continue
        value = closeness(lat, lon, landmark)
        key = (value, -landmark["radius_km"])
        if value > 0 and key > best_key:
            best_name = name
            best_key = key
    return best_name, best_key[0]
