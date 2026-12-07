"""FORK PATCH: the automatic thumbnail fetch honours its flag, which starts off.

On a 2020 Frame (QE43LS03TASXXN) a failed get_thumbnail for uncached Art Store
content is followed within about a second by the TV's art app disconnecting,
and the TV then leaves Art Mode for the HDMI input. Upstream keeps the
_thumbnail_fetch_enabled flag and an enable_thumbnail_fetch service, but the
poll only logs when the flag is off and fetches anyway. This fork gates the
fetch on the flag and starts with it off.

Reuses the exec'd _async_update_data harness from the art-poll gating tests.
"""

import unittest

from .test_art_poll_gated_on_art_mode import SENSOR, _Coordinator, _run


class _ArtOnScreen(_Coordinator):
    """Art Mode on, showing a different artwork than last time."""

    def __init__(self, fetch_enabled):
        super().__init__("on")
        self._thumbnail_fetch_enabled = fetch_enabled
        self._last_content_id = "MY_F0044"

        async def get_current():
            self._art_api.calls.append("get_current_artwork")
            return {"content_id": "SAM-S00012345", "category_id": "MY-C0004"}

        self._art_api.get_current = get_current

    async def _fetch_and_save_thumbnail(self, content_id):
        """Never awaited: the harness closes the coroutine it is handed."""


class FetchFlagTest(unittest.TestCase):
    def test_no_fetch_while_the_flag_is_off(self):
        coordinator = _ArtOnScreen(fetch_enabled=False)
        data = _run(coordinator)
        # The poll did read the new artwork, so only the flag held the fetch back.
        self.assertEqual(data["current_artwork"]["content_id"], "SAM-S00012345")
        self.assertEqual(coordinator.background_tasks, [])

    def test_the_service_can_still_turn_it_on(self):
        coordinator = _ArtOnScreen(fetch_enabled=True)
        data = _run(coordinator)
        self.assertEqual(data["current_artwork"]["content_id"], "SAM-S00012345")
        self.assertEqual(
            coordinator.background_tasks, ["frame_art_thumbnail_SAM-S00012345"]
        )


class SourceShapeTest(unittest.TestCase):
    def test_the_flag_starts_off(self):
        self.assertTrue(
            "self._thumbnail_fetch_enabled = False" in SENSOR,
            "the flag must start off",
        )
        self.assertFalse(
            "self._thumbnail_fetch_enabled = True" in SENSOR,
            "nothing may start the flag on",
        )

    def test_the_fetch_condition_checks_the_flag(self):
        start = SENSOR.index("            if (\n                content_id\n")
        end = SENSOR.index("):", start)
        self.assertTrue(
            "self._thumbnail_fetch_enabled" in SENSOR[start:end],
            "the fetch condition must check the flag",
        )


if __name__ == "__main__":
    unittest.main()
