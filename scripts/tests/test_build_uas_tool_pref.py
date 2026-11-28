"""Check UAS Tool profile values against the preferences UAS Tool 13.0.6 exports."""

import sys
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlparse
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from build_uas_tool_pref import RTSP_PORT, RTSPS_PORT, build_profile, build_uri


def entries(profile: bytes) -> dict[str, tuple[str, str]]:
    root = ET.fromstring(profile)
    return {entry.get("key"): (entry.get("class"), entry.text or "")
            for entry in root.findall("./preference/entry")}


class BuildUasToolPrefTests(unittest.TestCase):
    def test_profile_targets_the_default_atak_preference_group(self) -> None:
        root = ET.fromstring(build_profile("takbox.local", RTSP_PORT, "live/device/drone-01"))
        group = root.find("./preference")
        self.assertEqual((group.get("version"), group.get("name")),
                         ("1", "com.atakmap.app.civ_preferences"))

    def test_profile_without_account_clears_stale_credentials(self) -> None:
        values = entries(build_profile("takbox.local", RTSP_PORT, "alpha/uav1"))
        string, boolean = "class java.lang.String", "class java.lang.Boolean"
        expected = {
            "uastool.pref_video_broadcast_destination": (string, "RTSP-Push (Video Management System)"),
            "uastool.pref_video_dest_ip": (string, "takbox.local"),
            "uastool.pref_video_dest_port": (string, "8554"),
            "uastool.pref_broadcast_ssl": (boolean, "false"),
            "uastool.pref_video_broadcast_path": (string, "alpha/uav1"),
            "uastool.pref_video_dest_username": (string, ""),
            "uastool.pref_video_dest_password": (string, ""),
            "uastool.pref_rtsp_observer_url_reliable": (boolean, "true"),
            "uastool.pref_video_observer_url": (string, "rtsp://takbox.local:8554/alpha/uav1?tcp"),
            "uastool.pref_last_saved_RTSP_Observer_URL": (string, "rtsp://takbox.local:8554/alpha/uav1?tcp"),
        }
        self.assertEqual(values, expected)

    def test_profile_with_account_escapes_the_observer_url(self) -> None:
        values = entries(build_profile("192.168.137.1", RTSPS_PORT, "live/device/drone-01",
                                       "device-0a1b", "p@ss/word", use_ssl=True, reliable=False))
        self.assertEqual(values["uastool.pref_video_dest_username"][1], "device-0a1b")
        self.assertEqual(values["uastool.pref_video_dest_password"][1], "p@ss/word")
        self.assertEqual(values["uastool.pref_broadcast_ssl"][1], "true")
        self.assertEqual(values["uastool.pref_rtsp_observer_url_reliable"][1], "false")
        self.assertEqual(values["uastool.pref_video_observer_url"][1],
                         "rtsps://device-0a1b:p%40ss%2Fword@192.168.137.1:8322/live/device/drone-01")

    def test_profile_writes_resolution_and_bitrate_only_when_given(self) -> None:
        plain = entries(build_profile("takbox.local", RTSP_PORT, "alpha/uav1"))
        self.assertNotIn("uastool.pref_broadcast_size", plain)
        self.assertNotIn("uastool.pref_video_broadcast_bitrate", plain)
        values = entries(build_profile("takbox.local", RTSP_PORT, "alpha/uav1",
                                       broadcast_size="1280x720", broadcast_bitrate=2000))
        string = "class java.lang.String"
        self.assertEqual(values["uastool.pref_broadcast_size"], (string, "1280x720"))
        self.assertEqual(values["uastool.pref_video_broadcast_bitrate"], (string, "2000"))
        for kwargs in ({"broadcast_size": "1024x768"}, {"broadcast_bitrate": 50},
                       {"broadcast_bitrate": 20000}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                build_profile("takbox.local", RTSP_PORT, "alpha/uav1", **kwargs)

    def test_profile_rejects_invalid_values(self) -> None:
        for args in (("rtsp://takbox.local", RTSP_PORT, "live/a"), ("takbox.local", 0, "live/a"),
                     ("takbox.local", RTSP_PORT, ""), ("takbox.local", RTSP_PORT, "/live/a"),
                     ("takbox.local", RTSP_PORT, "live/a/"), ("takbox.local", RTSP_PORT, "live/a b"),
                     ("takbox.local", RTSP_PORT, "live/a", "", "secret"),
                     ("takbox.local", RTSP_PORT, "live/a", "user", "two\nlines")):
            with self.subTest(args=args), self.assertRaises(ValueError):
                build_profile(*args)

    def test_uri_is_a_tak_import_link_to_a_pref_file(self) -> None:
        url = "http://takbox.local:8765/d/token/uas-tool.pref"
        uri = urlparse(build_uri(url))
        self.assertEqual((uri.scheme, uri.netloc, uri.path), ("tak", "com.atakmap.app", "/import"))
        self.assertEqual(parse_qs(uri.query)["url"], [url])
        for bad in ("ftp://takbox.local/uas-tool.pref", "http://user:pw@takbox.local/uas-tool.pref",
                    "http://takbox.local:8765/d/token", "http://takbox.local/uas-tool.pref#x"):
            with self.subTest(url=bad), self.assertRaises(ValueError):
                build_uri(bad)


if __name__ == "__main__":
    unittest.main()
