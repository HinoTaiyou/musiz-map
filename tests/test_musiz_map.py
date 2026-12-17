import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import login
import share
from places import (
    KIND_COLOR,
    build_map,
    choose_places,
    listen_pins,
    map_point,
    nearest_listen,
    nearest_place,
    pin_layer,
    place_for_click,
    place_from_label,
    place_from_nominatim,
    place_from_photon,
    place_from_reverse,
    place_named,
    places_from_rows,
    pick_preview,
    tracks_from_itunes,
    remember_place,
    selected_pin,
    set_favorite,
    unseen_click,
)


class PlaceParseTest(unittest.TestCase):
    def test_uses_the_first_named_hit(self):
        place = place_from_nominatim(
            [{"name": "豊洲", "lat": "35.65", "lon": "139.79"}, {"name": "別", "lat": "1", "lon": "1"}],
            "豊洲",
        )
        self.assertEqual(place["name"], "豊洲")
        self.assertEqual(place["lat"], 35.65)
        self.assertEqual(place["lon"], 139.79)

    def test_blank_name_falls_back_to_the_query(self):
        place = place_from_nominatim([{"name": "", "lat": "35.6", "lon": "139.2"}], "高尾山")
        self.assertEqual(place["name"], "高尾山")

    def test_empty_or_broken_rows_are_absent(self):
        self.assertIsNone(place_from_nominatim([], "豊洲"))
        self.assertIsNone(place_from_nominatim([{"name": "豊洲"}], "豊洲"))


class PlaceMemoryTest(unittest.TestCase):
    def test_a_repeated_place_stays_favorite_and_moves_to_the_front(self):
        first = {"name": "豊洲", "lat": 35.65, "lon": 139.79}
        second = {"name": "高尾山", "lat": 35.62, "lon": 139.24}
        places = set_favorite(remember_place([], first), first, True)
        places = remember_place(places, second)
        places = remember_place(places, {"name": "豊洲駅", "lat": 35.65001, "lon": 139.79001})
        self.assertEqual(places[0]["name"], "豊洲駅")
        self.assertTrue(places[0]["favorite"])
        self.assertEqual(places[1]["name"], "高尾山")


class PinTest(unittest.TestCase):
    def test_every_sample_has_a_kind_color_and_a_song_line(self):
        pins = listen_pins()
        self.assertGreaterEqual(len(pins), 5)
        for pin in pins:
            self.assertIn(pin["kind"], KIND_COLOR)
            self.assertEqual(pin["color"], KIND_COLOR[pin["kind"]])
            self.assertIn(pin["song"], pin["line"])
            self.assertIn(pin["artist"], pin["line"])

    def test_a_click_on_a_sample_is_that_song(self):
        pin = listen_pins()[0]
        self.assertEqual(nearest_listen(pin["lat"], pin["lon"])["name"], pin["name"])
        self.assertIsNone(nearest_listen(pin["lat"] + 0.05, pin["lon"]))

    def test_selection_keeps_a_listen_pin_only(self):
        pin = listen_pins()[0]
        self.assertEqual(selected_pin({"listens": [pin], "search": [{"name": "検索"}]})["name"], pin["name"])
        self.assertIsNone(selected_pin({"search": [{"name": "検索", "song": ""}]}))
        self.assertIsNone(selected_pin({}))


class ClickTest(unittest.TestCase):
    def test_reverse_label_keeps_the_pressed_point(self):
        place = place_from_reverse(
            {"name": "豊洲駅", "address": {"suburb": "豊洲"}, "lat": "35.1", "lon": "139.1"},
            35.66,
            139.81,
        )
        self.assertEqual(place["name"], "豊洲駅")
        self.assertEqual(place["lat"], 35.66)
        self.assertEqual(place["lon"], 139.81)

    def test_reverse_label_skips_a_house_number(self):
        place = place_from_reverse({"address": {"house_number": "2", "suburb": "豊洲"}}, 35.6, 139.8)
        self.assertEqual(place["name"], "豊洲")

    def test_a_map_label_becomes_that_place(self):
        place = place_from_label(
            {
                "name": "牡丹町公園",
                "lat": 35.6697,
                "lon": 139.7952,
                "kind": "park",
                "subclass": "",
                "layer": "musiz-park-label",
            }
        )
        self.assertEqual(place["name"], "牡丹町公園")
        self.assertEqual(place["detail"], "公園")
        self.assertEqual((place["lat"], place["lon"]), (35.6697, 139.7952))
        self.assertNotIn("song", place)

    def test_a_blank_label_is_not_a_place(self):
        self.assertIsNone(place_from_label({"name": "", "lat": 35.6, "lon": 139.8, "kind": "building"}))
        self.assertIsNone(place_from_label(None))

    def test_a_road_label_stays_a_road(self):
        place = place_from_label(
            {"name": "越中島通り", "lat": 35.67, "lon": 139.79, "kind": "tertiary", "layer": "highway-name-minor"}
        )
        self.assertEqual(place["detail"], "道")

    def test_a_pressed_park_keeps_its_name_and_kind(self):
        place = place_from_photon(
            {
                "features": [
                    {
                        "properties": {
                            "name": "牡丹町公園",
                            "osm_key": "leisure",
                            "osm_value": "park",
                            "locality": "牡丹",
                            "district": "江東区",
                            "city": "東京都",
                            "country": "日本",
                        },
                        "geometry": {"type": "Point", "coordinates": [139.79518, 35.66970]},
                    }
                ]
            },
            35.66954,
            139.79532,
        )
        self.assertEqual(place["name"], "牡丹町公園")
        self.assertEqual(place["detail"], "公園")
        self.assertEqual(place["address"], "牡丹 · 江東区")
        self.assertEqual((place["lat"], place["lon"]), (35.66954, 139.79532))
        self.assertNotIn("song", place)

    def test_a_pressed_building_stays_a_place_without_a_song(self):
        place = place_from_photon(
            {
                "features": [
                    {
                        "properties": {
                            "name": "第3山屋マンション",
                            "osm_key": "building",
                            "osm_value": "residential",
                            "street": "永代通り",
                            "district": "江東区",
                        }
                    }
                ]
            },
            35.67,
            139.79,
        )
        self.assertEqual(place["name"], "第3山屋マンション")
        self.assertEqual(place["detail"], "建物")
        self.assertEqual(place["address"], "永代通り · 江東区")
        self.assertNotIn("song", place)

    def test_an_empty_photon_reply_still_names_the_pin(self):
        place = place_from_photon({"features": []}, 35.6, 139.8)
        self.assertEqual(place["name"], "選んだ場所")
        self.assertEqual((place["lat"], place["lon"]), (35.6, 139.8))

    def test_missing_reverse_still_names_the_pin(self):
        place = place_for_click(35.6, 139.8, {"error": "Unable to geocode"})
        self.assertEqual(place["name"], "選んだ場所")
        self.assertEqual((place["lat"], place["lon"]), (35.6, 139.8))

    def test_the_same_click_is_not_seen_twice(self):
        event = {"lat": 35.650004, "lng": 139.8}
        point = map_point(event)
        self.assertEqual(unseen_click(None, event), point)
        self.assertIsNone(unseen_click(point, event))
        self.assertIsNone(map_point({"lat": "北"}))

    def test_the_dropped_pin_is_separate_from_the_song_dots(self):
        canvas = build_map((35.665, 139.795), 12)
        self.assertNotIn("選んだ場所", canvas.get_root().render())
        layer = pin_layer({"name": "選んだ場所", "lat": 35.66, "lon": 139.82}, None, [])
        layer.add_to(canvas)
        rendered = canvas.get_root().render()
        self.assertIn("選んだ場所", rendered)
        self.assertIn("#d64545", rendered)

    def test_named_places_keep_their_name_on_the_map(self):
        canvas = build_map((35.67, 139.79), 16)
        layer = pin_layer(
            None,
            None,
            None,
            [{"name": "越中島公園", "lat": 35.67, "lon": 139.79, "kind": "公園", "preview": "https://example.test/preview.m4a"}],
        )
        layer.add_to(canvas)
        rendered = canvas.get_root().render()
        self.assertIn("越中島公園".encode("unicode_escape").decode(), rendered)
        self.assertIn("place-label", rendered)
        self.assertNotIn("__musizAudio", rendered)


class NearbyPlaceTest(unittest.TestCase):
    def test_rows_keep_a_business_name_and_a_short_address(self):
        places = places_from_rows(
            [
                {
                    "name": "Cafe Rin",
                    "lat": "35.6677",
                    "lon": "139.7988",
                    "category": "amenity",
                    "type": "cafe",
                    "display_name": "Cafe Rin, 牡丹町通り, 牡丹三丁目, 牡丹, 江東区, 東京, 135-0047, 日本",
                }
            ],
            "カフェ",
            "街",
        )
        self.assertEqual(places[0]["name"], "Cafe Rin")
        self.assertEqual(places[0]["detail"], "カフェ")
        self.assertEqual(places[0]["address"], "牡丹町通り · 江東区")
        self.assertEqual(places[0]["song"], "色彩都市")
        self.assertEqual(places[0]["artist"], "大貫妙子")

    def test_a_station_query_skips_a_city(self):
        places = places_from_rows(
            [
                {"name": "越中島", "lat": "35.67", "lon": "139.79", "category": "railway", "type": "station", "display_name": "越中島, 江東区, 東京都, 日本"},
                {"name": "江東区", "lat": "35.67", "lon": "139.80", "category": "boundary", "type": "city", "display_name": "江東区, 東京都, 日本"},
            ],
            "駅",
            "駅",
        )
        self.assertEqual([place["name"] for place in places], ["越中島"])
        self.assertEqual(places[0]["song"], "SPARKLE")

    def test_only_sea_parks_mountains_and_sights_are_kept(self):
        sea = places_from_rows(
            [
                {"name": "晴海臨海公園", "lat": "35.65", "lon": "139.79", "category": "leisure", "type": "park", "display_name": "晴海臨海公園, 江東区, 日本"},
                {"name": "江東区立臨海小学校", "lat": "35.65", "lon": "139.78", "category": "amenity", "type": "school", "display_name": "江東区立臨海小学校, 江東区, 日本"},
            ],
            "海",
            "海辺",
        )
        parks = places_from_rows(
            [
                {"name": "牡丹町公園", "lat": "35.66", "lon": "139.79", "category": "leisure", "type": "park", "display_name": "牡丹町公園, 江東区, 日本"},
                {"name": "Cafe Rin", "lat": "35.66", "lon": "139.80", "category": "amenity", "type": "cafe", "display_name": "Cafe Rin, 江東区, 日本"},
            ],
            "公園",
            "公園",
        )
        sights = places_from_rows(
            [
                {"name": "小網神社", "lat": "35.67", "lon": "139.79", "category": "amenity", "type": "place_of_worship", "display_name": "小網神社, 中央区, 日本"},
                {"name": "公開空地", "lat": "35.67", "lon": "139.78", "category": "leisure", "type": "garden", "display_name": "公開空地, 江東区, 日本"},
                {"name": "PARTY AREA", "lat": "35.66", "lon": "139.77", "category": "leisure", "type": "garden", "display_name": "PARTY AREA, 江東区, 日本"},
            ],
            "観光",
            "観光",
        )
        self.assertEqual([place["name"] for place in sea], ["晴海臨海公園"])
        self.assertEqual(sea[0]["song"], "海を見ていた午後")
        self.assertEqual([place["name"] for place in parks], ["牡丹町公園"])
        self.assertEqual([place["name"] for place in sights], ["小網神社"])
        self.assertEqual(sights[0]["song"], "色彩都市")

    def test_nearby_choice_mixes_kinds_and_drops_duplicates(self):
        places = [
            {"name": "晴海臨海公園", "lat": 35.658, "lon": 139.792, "kind": "海辺"},
            {"name": "晴海臨海公園", "lat": 35.6581, "lon": 139.792, "kind": "海辺"},
            {"name": "牡丹町公園", "lat": 35.669, "lon": 139.792, "kind": "公園"},
            {"name": "小網神社", "lat": 35.668, "lon": 139.793, "kind": "観光"},
        ]
        picked = choose_places(places, 35.665, 139.795, limit=3)
        self.assertEqual([place["name"] for place in picked], ["晴海臨海公園", "牡丹町公園", "小網神社"])

    def test_a_click_picks_the_nearest_named_place(self):
        places = [
            {"name": "Cafe Rin", "lat": 35.668, "lon": 139.799},
            {"name": "越中島公園", "lat": 35.672, "lon": 139.792},
        ]
        self.assertEqual(nearest_place(places, 35.6682, 139.7991)["name"], "Cafe Rin")
        self.assertIsNone(nearest_place(places, 35.70, 139.85))
        self.assertEqual(place_named(places, "越中島公園")["name"], "越中島公園")

    def test_preview_must_match_the_artist_and_the_title(self):
        results = [
            {"trackName": "Sparkle", "artistName": "M!LK", "previewUrl": "https://example.test/wrong.m4a"},
            {"trackName": "SPARKLE", "artistName": "山下達郎", "previewUrl": "https://example.test/right.m4a"},
        ]
        self.assertEqual(pick_preview(results, "SPARKLE", "山下達郎"), "https://example.test/right.m4a")
        self.assertIsNone(pick_preview(results[:1], "SPARKLE", "山下達郎"))

    def test_itunes_rows_keep_previewable_songs_only(self):
        results = [
            {"trackName": "色彩都市", "artistName": "大貫妙子", "previewUrl": "https://example.test/a.m4a", "primaryGenreName": "J-Pop"},
            {"trackName": "色彩都市", "artistName": "大貫妙子", "previewUrl": "https://example.test/dup.m4a"},
            {"trackName": "試聴なし", "artistName": "誰か", "previewUrl": ""},
            "broken",
        ]
        tracks = tracks_from_itunes(results, limit=4)
        self.assertEqual(len(tracks), 1)
        self.assertEqual(tracks[0]["song"], "色彩都市")
        self.assertEqual(tracks[0]["genre"], "J-Pop")


class UserAccountTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.patch = patch.object(login, "DB_PATH", Path(self.tmp.name) / "users.db")
        self.patch.start()
        login.init_db()

    def tearDown(self):
        self.patch.stop()
        self.tmp.cleanup()

    def test_signup_login_and_saved_genres(self):
        self.assertTrue(login.create_user("aoi", "secret"))
        self.assertFalse(login.create_user("aoi", "other"))
        self.assertTrue(login.verify_user("aoi", "secret"))
        self.assertFalse(login.verify_user("aoi", "nope"))
        self.assertIsNone(login.get_user_profile("aoi"))
        login.update_user_profile("aoi", "女性", "20代", ["J-POP", "K-POP"])
        profile = login.get_user_profile("aoi")
        self.assertEqual(profile["genres"], ["J-POP", "K-POP"])
        self.assertEqual(profile["age_group"], "20代")


class ShareTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.patch = patch.object(login, "DB_PATH", Path(self.tmp.name) / "users.db")
        self.patch.start()
        login.init_db()
        login.create_user("aoi", "secret")
        login.create_user("kei", "secret")
        self.toyosu = {
            "name": "豊洲",
            "lat": 35.6545,
            "lon": 139.7964,
            "kind": "海辺",
            "song": "海を見ていた午後",
            "artist": "荒井由実",
        }

    def tearDown(self):
        self.patch.stop()
        self.tmp.cleanup()

    def test_a_listen_is_private_until_the_owner_shares_it(self):
        saved = share.save_listen("aoi", self.toyosu)
        self.assertIsNotNone(saved)
        self.assertFalse(saved["shared"])
        again = share.save_listen("aoi", {**self.toyosu, "name": "豊洲駅", "lat": 35.65451})
        self.assertEqual(again["id"], saved["id"])
        self.assertEqual(len(share.my_listens("aoi")), 1)
        self.assertIsNone(share.save_listen("aoi", {"name": "豊洲", "lat": 35.65, "lon": 139.79}))
        self.assertFalse(share.share_listen("kei", saved["id"], True))
        self.assertTrue(share.share_listen("aoi", saved["id"], True))
        self.assertTrue(share.my_listens("aoi")[0]["shared"])
        self.assertNotIn("gender", share.my_listens("aoi")[0])

    def test_only_accepted_friends_see_a_shared_listen(self):
        saved = share.save_listen("aoi", self.toyosu)
        share.share_listen("aoi", saved["id"], True)
        self.assertEqual(share.request_friend("kei", "aoi"), "sent")
        self.assertEqual(share.incoming_requests("aoi"), ["kei"])
        self.assertEqual(share.outgoing_requests("kei"), ["aoi"])
        self.assertEqual(share.friend_listens("kei"), [])
        self.assertTrue(share.accept_friend("aoi", "kei"))
        seen = share.friend_listens("kei")
        self.assertEqual(seen[0]["song"], "海を見ていた午後")
        self.assertEqual(seen[0]["username"], "aoi")
        self.assertNotIn("gender", seen[0])
        share.share_listen("aoi", saved["id"], False)
        self.assertEqual(share.friend_listens("kei"), [])

    def test_a_returned_request_becomes_a_friendship(self):
        self.assertEqual(share.request_friend("aoi", "aoi"), "self")
        self.assertEqual(share.request_friend("aoi", "nobody"), "missing")
        self.assertEqual(share.request_friend("aoi", "kei"), "sent")
        self.assertEqual(share.request_friend("aoi", "kei"), "already")
        self.assertEqual(share.request_friend("kei", "aoi"), "accepted")
        self.assertEqual(share.friend_names("aoi"), ["kei"])
        self.assertEqual(share.friend_names("kei"), ["aoi"])
        self.assertTrue(share.remove_friend("aoi", "kei"))
        self.assertEqual(share.friend_names("aoi"), [])
        self.assertEqual(share.friend_names("kei"), [])
        self.assertTrue(share.decline_friend("kei", "aoi") is False)

    def test_a_declined_request_can_be_sent_again(self):
        share.request_friend("aoi", "kei")
        self.assertTrue(share.decline_friend("kei", "aoi"))
        self.assertEqual(share.incoming_requests("kei"), [])
        self.assertEqual(share.request_friend("aoi", "kei"), "sent")
