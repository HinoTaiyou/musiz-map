# 担当：音楽×地図の接続
# このファイルの役割：場所と日付から日の出・日の入りの時刻を計算し、時間帯（朝・昼・夕方・夜）を決める。
#   時計の時刻だけで決めると、「17時」は8月なら夕焼けなのに12月ではもう真っ暗、というずれが出る。
#   そこで、その日・その場所の太陽の動きを基準にする。インターネットは使わない（計算だけ）。
#
#   時間帯の決め方：
#     朝   … 日の出の30分前 〜 日の出の3時間後
#     夕方 … 日の入りの2時間前（ただし15時より前にはしない）〜 日の入りの30分後
#     昼   … 朝と夕方の間
#     夜   … それ以外
#   計算方法は NOAA（アメリカ海洋大気庁）の簡易式。誤差は数分程度。

import math
from datetime import datetime, timedelta

# 時間帯の幅（分）
MORNING_BEFORE_SUNRISE = 30
MORNING_AFTER_SUNRISE = 180
EVENING_BEFORE_SUNSET = 120
EVENING_EARLIEST_HOUR = 15   # 冬は日の入りが早いので、夕方はこれより前には始めない
EVENING_AFTER_SUNSET = 30


def sun_times(lat, lon, day, utc_offset_hours=9):
    """
    何をする関数か：その日の日の出・日の入りの時刻を計算する。
    引数：
        lat, lon         … 緯度・経度
        day              … 日付（date か datetime）
        utc_offset_hours … 時差（日本は 9）
    戻り値：(日の出, 日の入り) の datetime（時差なし・その土地の時刻）。白夜・極夜で計算できなければ (None, None)
    """
    n = day.timetuple().tm_yday
    gamma = 2 * math.pi / 365 * (n - 1)
    eqtime = 229.18 * (
        0.000075 + 0.001868 * math.cos(gamma) - 0.032077 * math.sin(gamma)
        - 0.014615 * math.cos(2 * gamma) - 0.040849 * math.sin(2 * gamma)
    )
    decl = (
        0.006918 - 0.399912 * math.cos(gamma) + 0.070257 * math.sin(gamma)
        - 0.006758 * math.cos(2 * gamma) + 0.000907 * math.sin(2 * gamma)
        - 0.002697 * math.cos(3 * gamma) + 0.00148 * math.sin(3 * gamma)
    )
    lat_rad = math.radians(lat)
    cos_ha = math.cos(math.radians(90.833)) / (math.cos(lat_rad) * math.cos(decl)) - math.tan(lat_rad) * math.tan(decl)
    if cos_ha < -1 or cos_ha > 1:
        return None, None
    ha = math.degrees(math.acos(cos_ha))

    midnight = datetime(day.year, day.month, day.day)
    sunrise = midnight + timedelta(minutes=720 - 4 * (lon + ha) - eqtime + utc_offset_hours * 60)
    sunset = midnight + timedelta(minutes=720 - 4 * (lon - ha) - eqtime + utc_offset_hours * 60)
    return sunrise, sunset


def clock_time_of_day(hour):
    """
    何をする関数か：日の出・日の入りが計算できないときに、時計の時刻だけで時間帯を決める。
    引数：hour … 0〜23
    戻り値："朝" / "昼" / "夕方" / "夜"
    """
    if 5 <= hour < 10:
        return "朝"
    if 10 <= hour < 16:
        return "昼"
    if 16 <= hour < 19:
        return "夕方"
    return "夜"


def time_of_day(lat, lon, now, utc_offset_hours=9):
    """
    何をする関数か：その場所・その時刻が、朝・昼・夕方・夜のどれかを決める。
    引数：
        lat, lon … 緯度・経度
        now      … 日時（時差情報は使わず、その土地の時刻として扱う）
    戻り値：("朝" / "昼" / "夕方" / "夜", 日の出, 日の入り)。日の出・日の入りは計算できなければ None
    """
    local = now.replace(tzinfo=None)
    sunrise, sunset = sun_times(lat, lon, local, utc_offset_hours)
    if sunrise is None:
        return clock_time_of_day(local.hour), None, None

    morning_start = sunrise - timedelta(minutes=MORNING_BEFORE_SUNRISE)
    morning_end = sunrise + timedelta(minutes=MORNING_AFTER_SUNRISE)
    evening_start = max(
        sunset - timedelta(minutes=EVENING_BEFORE_SUNSET),
        local.replace(hour=EVENING_EARLIEST_HOUR, minute=0, second=0, microsecond=0),
    )
    evening_end = sunset + timedelta(minutes=EVENING_AFTER_SUNSET)

    if morning_start <= local < morning_end:
        label = "朝"
    elif evening_start <= local < evening_end:
        label = "夕方"
    elif morning_end <= local < evening_start:
        label = "昼"
    else:
        label = "夜"
    return label, sunrise, sunset
