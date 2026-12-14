"""FORK PATCH: no thumbnail requests after an upload unless explicitly enabled.

On a 2020 Frame (QE43LS03TASXXN), on 14 Dec 2026, the TV left Art Mode for the
HDMI input about a second after the delayed thumbnail fetch for a piece that
folder sync had just uploaded, in the middle of a batch of uploads; the art
channel then wedged. A failed thumbnail fetch had the same effect in October.
_retry_new_thumbnail (folder sync, art_upload, batch and HTTP uploads) now does
nothing unless automatic thumbnail fetching was turned on with the
enable_thumbnail_fetch service. art_get_thumbnail and art_get_thumbnails_batch
still fetch when called.
"""

import asyncio
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest import mock

ROOT = Path(__file__).parents[1] / "custom_components" / "samsungtv_smart"
MEDIA_PLAYER = (ROOT / "media_player.py").read_text()
SENSOR = (ROOT / "sensor.py").read_text()


def _retry_fn():
    """Exec _retry_new_thumbnail on its own, with the names it uses."""
    start = MEDIA_PLAYER.index("    async def _retry_new_thumbnail")
    end = MEDIA_PLAYER.index("    async def async_art_delete", start)
    source = "\n".join(line[4:] for line in MEDIA_PLAYER[start:end].splitlines())
    namespace = {
        "asyncio": asyncio,
        "DOMAIN": "samsungtv_smart",
        "DATA_THUMBNAIL_AUTO_FETCH": "thumbnail_auto_fetch",
    }
    exec(source, namespace)  # noqa: S102 - test harness
    return namespace["_retry_new_thumbnail"]


class _Device:
    def __init__(self, enabled):
        data = {"entry1": {}}
        if enabled is not None:
            data["entry1"]["thumbnail_auto_fetch"] = enabled
        self.hass = SimpleNamespace(data={"samsungtv_smart": data})
        self._entry_id = "entry1"
        self._log = mock.MagicMock()
        self._thumbnail_retry_pending = set()
        self.fetched = []

    async def async_art_get_thumbnail(self, content_id):
        self.fetched.append(content_id)
        return {"success": True}


def _run(device):
    fn = _retry_fn()
    with mock.patch.object(asyncio, "sleep", new=mock.AsyncMock()):
        asyncio.run(fn(device, "MY_F0145"))


class PostUploadFetchTest(unittest.TestCase):
    def test_nothing_is_fetched_by_default(self):
        device = _Device(enabled=None)
        _run(device)
        self.assertEqual(device.fetched, [])
        self.assertEqual(device._thumbnail_retry_pending, set())

    def test_nothing_is_fetched_when_turned_off(self):
        device = _Device(enabled=False)
        _run(device)
        self.assertEqual(device.fetched, [])

    def test_it_still_fetches_when_turned_on(self):
        device = _Device(enabled=True)
        _run(device)
        self.assertEqual(device.fetched, ["MY_F0145"])


class SourceShapeTest(unittest.TestCase):
    def test_the_service_switch_also_sets_the_post_upload_flag(self):
        start = SENSOR.index("    async def async_enable_thumbnail_fetch")
        end = SENSOR.index("    async def ", start + 10)
        self.assertIn("DATA_THUMBNAIL_AUTO_FETCH", SENSOR[start:end])

    def test_the_gate_comes_before_any_wait_or_fetch(self):
        start = MEDIA_PLAYER.index("    async def _retry_new_thumbnail")
        block = MEDIA_PLAYER[start : MEDIA_PLAYER.index("async def async_art_delete")]
        self.assertLess(
            block.index("DATA_THUMBNAIL_AUTO_FETCH"),
            block.index("await asyncio.sleep(delay)"),
        )


if __name__ == "__main__":
    unittest.main()
