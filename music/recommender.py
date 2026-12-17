# 担当：D1（soundspot から移植）／ゆかりの地・季節・時間帯・場面の加点：音楽×地図の接続
# このファイルの役割：状況（context）から、合う曲を選んで理由を付ける。
#   推薦の流れ：
#     1. 状況（場所の種類・天気・時間帯）ごとに、data/rules.json の点数をムードタグへ加算し、上位2つを採用する
#     2. 曲ごとに、次の項目が当てはまれば点数を足す（点数の重みは rules.json の "weights"）
#          ゆかりの地 … 押した場所が、曲の places（例：湘南）の範囲に入っている   （data/landmarks.csv）
#                       範囲の狭い具体的な地名（鎌倉など、5km 以内）なら少し加点
#          季節       … 今の日付・月・季節が、曲の seasons に入っている
#                       （日付 12/24 ＞ 月 7|8 ＞ 季節名 夏 の順に点が高い。季節の決まった曲が季節外れなら減点）
#          時間帯     … 今の時間帯が、曲の times（例：夕方|夜）に入っている（時間帯の決まった曲が合わなければ少し減点）
#          場面       … 押した場所の種類が、曲の scenes（例：海・川沿い）に入っている
#          天気       … 今の天気が、曲の weathers（例：雨）に入っている（天気が分かるときだけ）
#          ムード     … 採用したムードタグと、曲の moods が一致した数
#          ジャンル   … ログインで選んだ好きなジャンルが、曲の genres に入っている（genres を渡したときだけ）
#          評価       … いいね +1／合わない -1
#     3. 点数の高い順に最大5曲を返す。ただし同じアーティストは2曲まで（いろいろな曲が出るように）。
#        同点の曲は、日付と場所で決まる順番に並べる（同じ日・同じ場所なら毎回同じ、日や場所が変わると入れ替わる）
#        各曲に「なぜ選ばれたか」の説明文（reason）を付ける
#   機械学習は使わない。点数の調整は rules.json を、曲の特徴の追加は songs.csv を書き換えるだけで行える。
#
#   例：8月の17時、江ノ島の海岸で押した場合
#     「真夏の果実」（places=湘南、seasons=7|8、times=夕方|夜、scenes=海・川沿い）は
#     ゆかりの地5 ＋ 季節3 ＋ 時間帯2 ＋ 場面2 ＋ ムード1 ＝ 13点 で1位になる

import csv
import hashlib
import json
import os

from music import landmarks as landmarks_module

# music フォルダ（このファイルがあるフォルダ）。data/ はこの中にある
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
RULES_PATH = os.path.join(BASE_DIR, "data", "rules.json")
SONGS_PATH = os.path.join(BASE_DIR, "data", "songs.csv")

# 調整用の設定値
MAX_SONGS = 5          # 返す曲の最大数
TOP_MOOD_COUNT = 2     # 採用するムードタグの数
MAX_PER_ARTIST = 2     # 同じアーティストの曲は何曲まで並べるか

# 状況のうち、rules.json で点数を見る項目
CONTEXT_KEYS = ["place_type", "weather", "time_of_day"]

# 点数の重み。rules.json に "weights" があればそちらを優先する
DEFAULT_WEIGHTS = {
    "place": 5, "place_specific": 1,
    "date": 5, "season": 3, "season_name": 2, "off_season": -4,
    "weather": 3,
    "time": 2, "off_time": -1,
    "scene": 2, "mood": 1, "genre": 3, "feedback": 1,
}

# この範囲（km）以下のゆかりの地は「具体的な地名」として place_specific を足す
SPECIFIC_PLACE_KM = 5

# 月 → 季節。rules.json に "season_by_month" があればそちらを優先する
DEFAULT_SEASON_BY_MONTH = {
    "1": "冬", "2": "冬", "3": "春", "4": "春", "5": "春", "6": "夏",
    "7": "夏", "8": "夏", "9": "秋", "10": "秋", "11": "秋", "12": "冬",
}

# songs.csv の「|」区切りの列
LIST_COLUMNS = ["moods", "seasons", "times", "scenes", "places", "weathers", "genres"]


def load_rules(path=RULES_PATH):
    """
    何をする関数か：rules.json（状況 → ムードタグの加点ルール・重み）を読み込む。
    引数：path … ファイルの場所（省略すると data/rules.json）
    戻り値：ルールの辞書
    """
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def split_tags(text):
    """
    何をする関数か：「|」区切りの文字列をリストにする。空の項目は捨てる。
    引数：text … 例："夕方|夜"
    戻り値：例：["夕方", "夜"]
    """
    tags = []
    for tag in (text or "").split("|"):
        tag = tag.strip()
        if tag != "":
            tags.append(tag)
    return tags


def load_songs(path=SONGS_PATH):
    """
    何をする関数か：songs.csv（曲データ）を読み込む。「#」で始まる行はコメントとして読み飛ばす。
    引数：path … ファイルの場所（省略すると data/songs.csv）
    戻り値：曲のリスト。1曲は {"id", "title", "artist", "youtube_id", "moods", "seasons", "times", "scenes", "places"}
            の辞書で、moods 以降はリスト（例：["開放的", "穏やか"]）。列が無い・空欄なら空のリスト
    """
    lines = []
    # utf-8-sig にしておくと、Excel で保存した CSV（先頭に BOM が付く）も読める
    with open(path, encoding="utf-8-sig", newline="") as f:
        for line in f:
            if line.strip() == "" or line.startswith("#"):
                continue
            lines.append(line)

    songs = []
    reader = csv.DictReader(lines)
    for row in reader:
        song = {
            "id": (row.get("id") or "").strip(),
            "title": (row.get("title") or "").strip(),
            "artist": (row.get("artist") or "").strip(),
            "youtube_id": (row.get("youtube_id") or "").strip(),
        }
        for column in LIST_COLUMNS:
            song[column] = split_tags(row.get(column))
        songs.append(song)
    return songs


def get_weights(rules):
    """
    何をする関数か：点数の重みを、rules.json の "weights" と初期値を合わせて作る。
    引数：rules … load_rules() の戻り値
    戻り値：{"place", "season", "time", "scene", "mood", "feedback"} の辞書
    """
    weights = dict(DEFAULT_WEIGHTS)
    weights.update(rules.get("weights", {}))
    return weights


def season_of(month, rules=None):
    """
    何をする関数か：月から季節を決める。
    引数：month … 1〜12、rules … load_rules() の戻り値（省略すると初期値の対応表）
    戻り値："春" / "夏" / "秋" / "冬"
    """
    table = dict(DEFAULT_SEASON_BY_MONTH)
    if rules:
        table.update(rules.get("season_by_month", {}))
    return table.get(str(month), "")


def calc_mood_scores(context, rules):
    """
    何をする関数か：状況に合わせて、ムードタグごとの合計点を計算する。
    引数：
        context … {"place_type": "公園・自然", "weather": "晴れ", "time_of_day": "夕方", ...}
        rules   … load_rules() で読み込んだ辞書
    戻り値：{ムードタグ: 合計点} の辞書（例：{"穏やか": 2, "開放的": 2, "ノスタルジック": 2}）
    """
    scores = {}
    for key in CONTEXT_KEYS:
        value = context.get(key)                 # 例："公園・自然"
        rules_for_key = rules.get(key, {})       # 例：rules["place_type"]
        points = rules_for_key.get(value, {})    # 例：{"穏やか": 2, "開放的": 1}
        for tag in points:
            scores[tag] = scores.get(tag, 0) + points[tag]
    return scores


def get_score(item):
    """
    何をする関数か：並べ替え（sort）のときに使う「点数」を取り出す。
    引数：item … "score" を持つ辞書
    戻り値：点数
    """
    return item["score"]


def pick_top_moods(mood_scores, count=TOP_MOOD_COUNT):
    """
    何をする関数か：合計点の高いムードタグを上位から count 個選ぶ。0点以下のタグは選ばない。
    引数：mood_scores … calc_mood_scores() の戻り値、count … 選ぶ数
    戻り値：[{"tag": "開放的", "score": 3}, ...] のリスト
    """
    items = []
    for tag in mood_scores:
        if mood_scores[tag] > 0:
            items.append({"tag": tag, "score": mood_scores[tag]})

    # 点数の高い順に並べる。同点のときは rules.json に先に出てきたタグが前になる
    # TODO(D1): 同点のときの決め方を検討する。ヒント：場所のタグを優先する、ランダムにする、など
    items.sort(key=get_score, reverse=True)
    return items[:count]


def match_features(song, context, rules, landmarks):
    """
    何をする関数か：曲の特徴（ゆかりの地・季節・時間帯・場面）のうち、今の状況に当てはまるものを調べる。
    引数：
        song      … 曲の辞書（load_songs() の1件）
        context   … 状況の辞書。"lat", "lon", "month" が無い項目は調べない
        rules     … load_rules() の戻り値
        landmarks … landmarks.load_landmarks() の戻り値
    戻り値：{"place": (名前, 0〜1), "season": 一致した季節か月 か None, "time": 時間帯 か None,
             "scene": 場面 か None, "weather": 天気 か None}
    """
    found = {"place": (None, 0.0), "season": None, "season_level": None, "off_season": False,
             "time": None, "off_time": False, "scene": None, "weather": None}

    if song.get("places") and context.get("lat") is not None and context.get("lon") is not None:
        found["place"] = landmarks_module.best_place(context["lat"], context["lon"], song["places"], landmarks)

    month = context.get("month")
    if song.get("seasons") and month:
        day = context.get("day")
        if day and (str(month) + "/" + str(day)) in song["seasons"]:
            found["season"] = str(month) + "月" + str(day) + "日"
            found["season_level"] = "date"
        elif str(month) in song["seasons"]:
            found["season"] = str(month) + "月"
            found["season_level"] = "season"
        elif season_of(month, rules) in song["seasons"]:
            found["season"] = season_of(month, rules)
            found["season_level"] = "season_name"
        else:
            found["off_season"] = True

    if song.get("times") and context.get("time_of_day"):
        if context["time_of_day"] in song["times"]:
            found["time"] = context["time_of_day"]
        else:
            found["off_time"] = True

    if context.get("place_type") in song.get("scenes", []):
        found["scene"] = context["place_type"]

    if context.get("weather") and context["weather"] in song.get("weathers", []):
        found["weather"] = context["weather"]

    return found


def make_reason(matched_tags, feedback_score, features=None):
    """
    何をする関数か：曲が選ばれた理由の説明文を作る。
    引数：
        matched_tags   … 一致したムードタグのリスト
        feedback_score … その曲の評価点
        features       … match_features() の戻り値（省略するとムードと評価だけで説明する）
    戻り値：説明文（例：湘南ゆかりの曲・8月の曲・夕方に合う・海・川沿いに合う／「ノスタルジック」が一致しました）
    """
    parts = []
    if features:
        place_name, closeness = features["place"]
        if place_name and closeness > 0:
            parts.append(place_name + "ゆかりの曲" + ("" if closeness >= 1 else "（少し離れています）"))
        if features["season"]:
            parts.append(features["season"] + "の曲")
        if features.get("weather"):
            parts.append(features["weather"] + "の日に合う")
        if features["time"]:
            parts.append(features["time"] + "に合う")
        if features["scene"]:
            parts.append(features["scene"] + "に合う")
        if features.get("genres"):
            parts.append("好きな" + "・".join(features["genres"]) + "の曲")

    if len(matched_tags) > 0:
        mood_text = ""
        for tag in matched_tags:
            mood_text = mood_text + "「" + tag + "」"
        parts.append(mood_text + "が一致しました")

    if len(parts) > 0:
        reason = "・".join(parts)
    else:
        reason = "一致するムードはありませんが、候補として選びました"

    if feedback_score > 0:
        reason = reason + "（いいね評価で加点）"
    elif feedback_score < 0:
        reason = reason + "（「合わない」評価で減点）"
    return reason


def score_song(song, top_tags, feedback_scores, context=None, rules=None, landmarks=None, genres=None):
    """
    何をする関数か：1曲の点数を計算する。
    引数：
        song            … 曲の辞書（load_songs() の1件）
        top_tags        … 採用したムードタグのリスト（例：["開放的", "ノスタルジック"]）
        feedback_scores … {曲のID: 評価点} の辞書
        context, rules, landmarks … ゆかりの地・季節・時間帯・場面の加点に使う（省略するとムードと評価だけ）
        genres          … 好きなジャンルのリスト（例：["J-POP", "ロック"]）。曲の genres に1つでも入っていれば加点
    戻り値：(点数, 一致したタグのリスト, 評価点, match_features() の戻り値) の4つ。
            match_features() の戻り値には "points"（[(項目名, 点数), ...] の内訳）も入る
    """
    rules = rules or {}
    weights = get_weights(rules)

    matched_tags = []
    for tag in song["moods"]:
        if tag in top_tags:
            matched_tags.append(tag)

    landmarks = landmarks or {}
    features = match_features(song, context or {}, rules, landmarks)

    feedback_score = feedback_scores.get(song["id"], 0)

    liked = [genre for genre in song.get("genres", []) if genre in (genres or [])]
    features["genres"] = liked

    # 点数の内訳。画面で「なぜこの点数か」を確かめられるように、項目ごとに残す
    points = []
    place_name, closeness = features["place"]
    if place_name and closeness > 0:
        points.append(("ゆかりの地（" + place_name + "）", round(closeness * weights["place"], 2)))
        if closeness >= 1 and landmarks[place_name]["radius_km"] <= SPECIFIC_PLACE_KM:
            points.append(("具体的な地名", weights["place_specific"]))
    if features["season_level"]:
        points.append((features["season"], weights[features["season_level"]]))
    if features["off_season"]:
        points.append(("季節外れ", weights["off_season"]))
    if features.get("weather"):
        points.append((features["weather"], weights["weather"]))
    if features["time"]:
        points.append((features["time"], weights["time"]))
    if features["off_time"]:
        points.append(("時間帯外れ", weights["off_time"]))
    if features["scene"]:
        points.append((features["scene"], weights["scene"]))
    if liked:
        points.append(("好きなジャンル（" + "・".join(liked) + "）", weights["genre"]))
    if matched_tags:
        points.append(("ムード×" + str(len(matched_tags)), len(matched_tags) * weights["mood"]))
    if feedback_score:
        points.append(("評価", feedback_score * weights["feedback"]))

    features["points"] = points
    score = sum(value for _, value in points)
    return round(score, 2), matched_tags, feedback_score, features


def tie_breaker(song_id, context):
    """
    何をする関数か：同点の曲の並び順を決める数を作る。日付と場所（約1km 単位）が同じなら毎回同じ数になる。
    引数：song_id … 曲のID、context … 状況の辞書（"date", "lat", "lon" を使う。無ければ使わない）
    戻り値：0〜1 の数
    """
    lat = context.get("lat")
    lon = context.get("lon")
    seed = "|".join([
        str(song_id),
        str(context.get("date", "")),
        str(round(lat, 2)) if lat is not None else "",
        str(round(lon, 2)) if lon is not None else "",
    ])
    return int(hashlib.md5(seed.encode("utf-8")).hexdigest()[:8], 16) / 0xFFFFFFFF


def pick_varied(candidates, count=MAX_SONGS, max_per_artist=MAX_PER_ARTIST):
    """
    何をする関数か：点数順に並んだ候補から、同じアーティストが偏らないように count 曲選ぶ。
    引数：candidates … 点数の高い順の曲のリスト、count … 選ぶ数、max_per_artist … 1アーティストあたりの上限
    戻り値：選んだ曲のリスト（足りなければ、上限を超えた曲で埋める）
    """
    picked = []
    skipped = []
    per_artist = {}
    for song in candidates:
        artist = song.get("artist", "")
        if per_artist.get(artist, 0) >= max_per_artist:
            skipped.append(song)
            continue
        per_artist[artist] = per_artist.get(artist, 0) + 1
        picked.append(song)
        if len(picked) == count:
            return picked
    return (picked + skipped)[:count]


def recommend(context, feedback_scores=None, rules=None, songs=None, landmarks=None, count=MAX_SONGS, genres=None):
    """
    何をする関数か：状況から、おすすめの曲を最大 MAX_SONGS 曲選ぶ。
    引数：
        context         … 状況の辞書。{"place_type", "weather", "time_of_day"} に加え、
                          "month"（1〜12）、"lat"・"lon"（押した場所）があれば季節・ゆかりの地も使う
        feedback_scores … {曲のID: 評価点} の辞書（省略すると評価なし）
        rules, songs, landmarks … テスト用。省略すると data フォルダのファイルを読み込む
        count           … 返す曲の数（検証用に増やせる）
        genres          … 好きなジャンルのリスト（省略するとジャンルは見ない）
    戻り値：{"moods": [...], "songs": [...]} の辞書。各曲の "points" は点数の内訳 [(項目名, 点数), ...]
    """
    if feedback_scores is None:
        feedback_scores = {}
    if rules is None:
        rules = load_rules()
    if songs is None:
        songs = load_songs()
    if landmarks is None:
        landmarks = landmarks_module.load_landmarks()

    mood_scores = calc_mood_scores(context, rules)
    moods = pick_top_moods(mood_scores, TOP_MOOD_COUNT)

    top_tags = []
    for mood in moods:
        top_tags.append(mood["tag"])

    candidates = []
    for song in songs:
        score, matched_tags, feedback_score, features = score_song(
            song, top_tags, feedback_scores, context, rules, landmarks, genres
        )
        candidates.append({
            "id": song["id"],
            "title": song["title"],
            "artist": song["artist"],
            "youtube_id": song["youtube_id"],
            "moods": song["moods"],
            "score": score,
            "points": features["points"],
            "reason": make_reason(matched_tags, feedback_score, features),
        })

    # 点数の高い順に並べる。同点のときは tie_breaker() の順（日付と場所で決まる）
    candidates.sort(key=lambda item: (-item["score"], tie_breaker(item["id"], context)))
    return {"moods": moods, "songs": pick_varied(candidates, count=count)}
