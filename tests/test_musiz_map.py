import unittest

from musiz_map import KIND_COLOR, listen_pins, place_from_nominatim, remember_place, selected_pin, set_favorite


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

    def test_selection_keeps_a_listen_pin_only(self):
        pin = listen_pins()[0]
        self.assertEqual(selected_pin({"listens": [pin], "search": [{"name": "検索"}]})["name"], pin["name"])
        self.assertIsNone(selected_pin({"search": [{"name": "検索", "song": ""}]}))
        self.assertIsNone(selected_pin({}))
