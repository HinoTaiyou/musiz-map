# musiz-map

地図に書いてある名前を押すと、その場所が出るアプリです。

## 起動

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

ブラウザで http://localhost:8502 を開きます。現在地は Safari か Chrome で、右下のボタンから位置情報を許可すると出ます。

## このページが使っているもの

APIキーは不要です。

- **Streamlit** … 画面
- **MapLibre GL** … 地図を動かすライブラリ
- **OpenFreeMap** … 地図の絵と、公園・山・海・観光名所などの名前。中身は OpenStreetMap
- **Nominatim** … 検索欄の地名検索。OpenStreetMap の検索
- **ブラウザの位置情報** … 右下のボタンで現在地を出す
- **アプリ内の曲リスト** … 「この場所の曲」タブの見本。勝手には再生しない

## フォルダ

- `app.py` … 画面。これを起動する
- `map/index.html` … 地図本体
- `map/view.py` … 画面と地図の接続
- `places.py` … 場所の名前、検索、履歴
- `tests/` … テスト
- `requirements.txt` … 必要なライブラリ
- `.streamlit/` … 色などの設定

`.venv/` は自分のパソコンの中だけで、共有しません。
