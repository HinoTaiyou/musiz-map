# 担当：音楽×地図の接続
# このファイルの役割：地図（檜野/map_ui）で押した場所の種類を、推薦で使う「場所の種類」に変換する。
#   地図は OpenFreeMap（OpenMapTiles 形式）を使っていて、押した場所の情報に
#     kind     … 大きな分類（例："park"、"place_of_worship"、"railway"）
#     subclass … 細かい分類（例："garden"、"station"）
#     layer    … 押した文字が属する地図のレイヤー名（例："water_name_point_label"）
#   が入っている。これを rules.json の "place_type" の名前（下の PLACE_TYPES）に変換する。
#   元の soundspot では周辺施設を Overpass API に問い合わせる予定だったが、
#   地図が種類を教えてくれるので、ここでは変換表だけで済む。

from music.places import PLACE_TYPES

# どれにも当てはまらないときの種類（rules.json で加点なし）
OTHER = "その他"

# 分類名 → 場所の種類 の変換表。subclass → kind の順に探す
# TODO: 実際に地図をいろいろ押して、"その他" になってしまう分類があれば追加する
KIND_TO_PLACE_TYPE = {
    # 公園・自然
    "park": "公園・自然",
    "garden": "公園・自然",
    "playground": "公園・自然",
    "nature_reserve": "公園・自然",
    "zoo": "公園・自然",
    "campsite": "公園・自然",
    "peak": "公園・自然",
    "volcano": "公園・自然",
    "forest": "公園・自然",
    "wood": "公園・自然",
    "viewpoint": "公園・自然",
    "golf": "公園・自然",
    # 海・川沿い
    "beach": "海・川沿い",
    "sea": "海・川沿い",
    "ocean": "海・川沿い",
    "bay": "海・川沿い",
    "strait": "海・川沿い",
    "lake": "海・川沿い",
    "water": "海・川沿い",
    "river": "海・川沿い",
    "stream": "海・川沿い",
    "canal": "海・川沿い",
    "harbor": "海・川沿い",
    "marina": "海・川沿い",
    "aquarium": "海・川沿い",
    "swimming_pool": "海・川沿い",
    "island": "海・川沿い",
    "islet": "海・川沿い",
    "cape": "海・川沿い",
    "coastline": "海・川沿い",
    # 駅・繁華街
    "railway": "駅・繁華街",
    "station": "駅・繁華街",
    "subway": "駅・繁華街",
    "bus": "駅・繁華街",
    "aerodrome": "駅・繁華街",
    "shop": "駅・繁華街",
    "mall": "駅・繁華街",
    "department_store": "駅・繁華街",
    "restaurant": "駅・繁華街",
    "fast_food": "駅・繁華街",
    "cafe": "駅・繁華街",
    "bar": "駅・繁華街",
    "cinema": "駅・繁華街",
    "theatre": "駅・繁華街",
    "stadium": "駅・繁華街",
    "music": "駅・繁華街",
    # 神社・寺・史跡
    "place_of_worship": "神社・寺・史跡",
    "shrine": "神社・寺・史跡",
    "temple": "神社・寺・史跡",
    "castle": "神社・寺・史跡",
    "monument": "神社・寺・史跡",
    "memorial": "神社・寺・史跡",
    "ruins": "神社・寺・史跡",
    "archaeological_site": "神社・寺・史跡",
    "historic": "神社・寺・史跡",
}

# レイヤー名の先頭 → 場所の種類（分類名で決まらなかったときに使う）
LAYER_PREFIX_TO_PLACE_TYPE = {
    "water_name": "海・川沿い",
    "waterway": "海・川沿い",
    "poi_transit": "駅・繁華街",
    "airport": "駅・繁華街",
    "musiz-peak": "公園・自然",
}

# 変換表の書き間違い（rules.json に無い名前）に早く気づくための確認
for _place_type in list(KIND_TO_PLACE_TYPE.values()) + list(LAYER_PREFIX_TO_PLACE_TYPE.values()):
    assert _place_type in PLACE_TYPES, "PLACE_TYPES に無い種類が変換表にあります：" + _place_type


# 地図の分類で決まらなかったとき、場所の名前の「終わり方」で決める（例：「品川駅」→ 駅、「片瀬西浜」→ 浜）
NAME_ENDINGS_TO_PLACE_TYPE = [
    (("駅", "商店街", "横丁", "センター街", "モール", "ストリート"), "駅・繁華街"),
    (("神社", "寺", "大社", "神宮", "稲荷", "八幡宮", "天満宮", "城", "城跡", "史跡"), "神社・寺・史跡"),
    (("海岸", "海浜", "海水浴場", "ビーチ", "浜", "岬", "港", "湾", "灯台", "川", "湖", "池", "運河", "島"), "海・川沿い"),
    (("公園", "庭園", "植物園", "緑地", "森", "山", "岳", "丘", "高原", "広場", "動物園"), "公園・自然"),
]


def to_place_type(kind="", subclass="", layer="", name=""):
    """
    何をする関数か：地図で押した場所の分類から、推薦用の「場所の種類」を決める。
    引数：
        kind     … 地図の大きな分類（例："park"）。無ければ空文字
        subclass … 地図の細かい分類（例："garden"）。無ければ空文字
        layer    … 押した文字のレイヤー名（例："water_name_point_label"）。無ければ空文字
        name     … 場所の名前（例："片瀬西浜"）。分類で決まらないときに使う
    戻り値：PLACE_TYPES のどれか（例："公園・自然"）。分からなければ "その他"
    """
    for category in (subclass, kind):
        key = str(category or "").strip().lower()
        if key in KIND_TO_PLACE_TYPE:
            return KIND_TO_PLACE_TYPE[key]

    layer_text = str(layer or "")
    for prefix, place_type in LAYER_PREFIX_TO_PLACE_TYPE.items():
        if layer_text.startswith(prefix):
            return place_type

    name_text = str(name or "").strip()
    for endings, place_type in NAME_ENDINGS_TO_PLACE_TYPE:
        if name_text.endswith(endings):
            return place_type

    return OTHER
