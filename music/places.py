# 担当：C2
# このファイルの役割：緯度・経度の周りにある施設を調べ、場所の種類を次のどれかで返す。
#   "公園・自然" / "海・川沿い" / "駅・繁華街" / "神社・寺・史跡" / "その他"
#   現在は外枠のため、常に "公園・自然" を返すダミーになっている。
#   ここで返す文字列は data/rules.json の "place_type" の名前と一致させること。

# 返してよい場所の種類の一覧（rules.json の "place_type" と同じ。"その他" は加点なし）
PLACE_TYPES = ["公園・自然", "海・川沿い", "駅・繁華街", "神社・寺・史跡", "その他"]

# 外部APIに失敗したときなどに使う値
DEFAULT_PLACE_TYPE = "公園・自然"

# 周辺施設を探す範囲（メートル）
SEARCH_RADIUS = 300


def get_place_type(lat, lng):
    """
    何をする関数か：指定した場所の周りの施設から、場所の種類を判定する。
    引数：lat … 緯度、lng … 経度
    戻り値：PLACE_TYPES のどれか（文字列）
    """
    # TODO(C2): Overpass API に周辺施設を問い合わせる。ヒント：requests.post("https://overpass-api.de/api/interpreter", data={"data": build_overpass_query(lat, lng)}, timeout=10)
    # TODO(C2): 戻ってきた JSON の ["elements"] の各要素の "tags" を classify_tags() に渡し、一番多かった種類を返す。ヒント：見つからなければ "その他"
    return DEFAULT_PLACE_TYPE


def build_overpass_query(lat, lng):
    """
    何をする関数か：Overpass API に送る検索文（Overpass QL）を作る。
    引数：lat … 緯度、lng … 経度
    戻り値：検索文（文字列）
    """
    around = "(around:" + str(SEARCH_RADIUS) + "," + str(lat) + "," + str(lng) + ")"
    # TODO(C2): 探すタグを増やす・調整する。ヒント：https://wiki.openstreetmap.org/wiki/Map_features でタグを調べられる
    query = (
        "[out:json][timeout:10];("
        + "nwr" + around + "[leisure=park];"
        + "nwr" + around + "[natural=water];"
        + "nwr" + around + "[waterway=river];"
        + "nwr" + around + "[railway=station];"
        + "nwr" + around + "[amenity=place_of_worship];"
        + "nwr" + around + "[historic];"
        + ");out tags 30;"
    )
    return query


def classify_tags(tags):
    """
    何をする関数か：OpenStreetMap の施設1件のタグから、場所の種類を決める。
    引数：tags … タグの辞書（例：{"leisure": "park", "name": "清澄庭園"}）
    戻り値：PLACE_TYPES のどれか
    """
    # TODO(C2): 判定ルールを完成させる。ヒント：natural=beach / coastline、shop、amenity=restaurant なども使う
    if tags.get("leisure") == "park":
        return "公園・自然"
    if tags.get("natural") == "water" or tags.get("waterway") == "river":
        return "海・川沿い"
    if tags.get("railway") == "station":
        return "駅・繁華街"
    if tags.get("amenity") == "place_of_worship" or "historic" in tags:
        return "神社・寺・史跡"
    return "その他"
