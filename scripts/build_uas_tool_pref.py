#!/usr/bin/env python3
"""Build an ATAK UAS Tool 13 RTSP-Push preference file and its import QR code."""

from __future__ import annotations

import argparse
from pathlib import Path
from urllib.parse import quote, urlsplit
from xml.etree import ElementTree as ET


# UAS Tool keeps its preferences in ATAK's default SharedPreferences group.
PREFERENCE_GROUP = "com.atakmap.app.civ_preferences"
DESTINATION = "RTSP-Push (Video Management System)"
PROFILE_FILENAME = "uas-tool.pref"
RTSP_PORT = 8554
RTSPS_PORT = 8322
# The four choices of the Broadcast Size setting. UAS Tool keeps the source aspect ratio and
# never upscales: 640x480 from a 1280x720 source publishes 640x360.
BROADCAST_SIZES = ("320x240", "640x480", "1280x720", "1920x1080")
# The setting page offers 400, 700, 900, 2000 and 3000 kbps; other values in between also work.
MIN_BITRATE_KBPS, MAX_BITRATE_KBPS = 100, 10000


def observer_url(host: str, port: int, stream_path: str, username: str = "",
                 password: str | None = None, *, use_ssl: bool = False, reliable: bool = True) -> str:
    """Return the URL UAS Tool generates for observers of this broadcast."""
    credentials = ""
    if username:
        credentials = quote(username, safe="")
        if password:
            credentials += ":" + quote(password, safe="")
        credentials += "@"
    return (f"{'rtsps' if use_ssl else 'rtsp'}://{credentials}{host}:{port}/"
            f"{quote(stream_path, safe='/')}{'?tcp' if reliable else ''}")


def build_profile(host: str, port: int, stream_path: str, username: str = "",
                  password: str | None = None, *, use_ssl: bool = False, reliable: bool = True,
                  broadcast_size: str | None = None, broadcast_bitrate: int | None = None) -> bytes:
    if not host or "://" in host or "/" in host:
        raise ValueError("--host must be a DNS name or IP address without a scheme or path")
    if not 1 <= port <= 65535:
        raise ValueError("--port must be between 1 and 65535")
    if (not stream_path or stream_path.startswith("/") or stream_path.endswith("/")
            or any(ord(char) < 33 for char in stream_path)):
        raise ValueError("--stream-path must be a full path without a leading or trailing slash")
    if password is not None and (not password or "\n" in password or "\r" in password):
        raise ValueError("Publishing password must be a nonempty single line")
    if password is not None and not username:
        raise ValueError("--username is required with a publishing password")
    if broadcast_size is not None and broadcast_size not in BROADCAST_SIZES:
        raise ValueError("--broadcast-size must be one of " + ", ".join(BROADCAST_SIZES))
    if broadcast_bitrate is not None and not MIN_BITRATE_KBPS <= broadcast_bitrate <= MAX_BITRATE_KBPS:
        raise ValueError(f"--broadcast-bitrate must be between {MIN_BITRATE_KBPS} and {MAX_BITRATE_KBPS} kbps")

    url = observer_url(host, port, stream_path, username, password, use_ssl=use_ssl, reliable=reliable)
    root = ET.Element("preferences")
    group = ET.SubElement(root, "preference", {"version": "1", "name": PREFERENCE_GROUP})
    values = {
        "uastool.pref_video_broadcast_destination": ("class java.lang.String", DESTINATION),
        "uastool.pref_video_dest_ip": ("class java.lang.String", host),
        "uastool.pref_video_dest_port": ("class java.lang.String", str(port)),
        "uastool.pref_broadcast_ssl": ("class java.lang.Boolean", str(use_ssl).lower()),
        "uastool.pref_video_broadcast_path": ("class java.lang.String", stream_path),
        "uastool.pref_video_dest_username": ("class java.lang.String", username),
        # Always written: an import cannot remove a password left by an earlier profile.
        "uastool.pref_video_dest_password": ("class java.lang.String", password or ""),
        "uastool.pref_rtsp_observer_url_reliable": ("class java.lang.Boolean", str(reliable).lower()),
        # UAS Tool does not regenerate the observer URL after an import.
        "uastool.pref_video_observer_url": ("class java.lang.String", url),
        "uastool.pref_last_saved_RTSP_Observer_URL": ("class java.lang.String", url),
    }
    # Optional: left out, the device keeps its own resolution and bitrate.
    if broadcast_size is not None:
        values["uastool.pref_broadcast_size"] = ("class java.lang.String", broadcast_size)
    if broadcast_bitrate is not None:
        values["uastool.pref_video_broadcast_bitrate"] = ("class java.lang.String", str(broadcast_bitrate))
    for key, (type_name, value) in values.items():
        ET.SubElement(group, "entry", {"key": key, "class": type_name}).text = value
    ET.indent(root, space="  ")
    return ET.tostring(root, encoding="utf-8", xml_declaration=True) + b"\n"


def build_uri(profile_url: str) -> str:
    parsed = urlsplit(profile_url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("--profile-url must be an absolute HTTP or HTTPS URL")
    if parsed.username or parsed.password or parsed.fragment:
        raise ValueError("--profile-url must not contain credentials or a fragment")
    if not parsed.path.lower().endswith(".pref"):
        raise ValueError("--profile-url must end with .pref so that ATAK imports it as preferences")
    return "tak://com.atakmap.app/import?url=" + quote(profile_url, safe="")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", required=True)
    parser.add_argument("--port", type=int,
                        help=f"Default: {RTSP_PORT} for RTSP, or {RTSPS_PORT} with --ssl")
    parser.add_argument("--ssl", action="store_true",
                        help="Publish with RTSPS; UAS Tool does not verify the server certificate")
    parser.add_argument("--stream-path", required=True, help="Full path, for example live/device/drone-01")
    parser.add_argument("--username", default="")
    parser.add_argument("--no-reliable", action="store_true",
                        help="Do not ask observers to read the stream over TCP")
    parser.add_argument("--broadcast-size", choices=BROADCAST_SIZES,
                        help="Broadcast resolution; omit to keep the device's setting")
    parser.add_argument("--broadcast-bitrate", type=int,
                        help="Broadcast bitrate in kbps; omit to keep the device's setting")
    parser.add_argument("--profile-url", required=True)
    parser.add_argument("--password-file", type=Path,
                        help="Read the MediaMTX publishing password from a local file")
    parser.add_argument("--allow-http-password", action="store_true",
                        help="Explicitly allow password delivery over plain HTTP on a trusted LAN")
    parser.add_argument("--output-dir", type=Path, default=Path("runtime/packages/uas-tool"))
    args = parser.parse_args()

    uri = build_uri(args.profile_url)
    password = None
    if args.password_file:
        if urlsplit(args.profile_url).scheme == "http" and not args.allow_http_password:
            parser.error("HTTP delivery of a password requires --allow-http-password")
        password = args.password_file.read_text(encoding="utf-8").rstrip("\r\n")
    port = args.port or (RTSPS_PORT if args.ssl else RTSP_PORT)
    profile = build_profile(args.host, port, args.stream_path, args.username, password,
                            use_ssl=args.ssl, reliable=not args.no_reliable,
                            broadcast_size=args.broadcast_size, broadcast_bitrate=args.broadcast_bitrate)
    try:
        import qrcode
    except ImportError as exc:
        raise SystemExit("Install qrcode==8.2 and Pillow to generate the PNG") from exc

    args.output_dir.mkdir(parents=True, exist_ok=True)
    profile_path = args.output_dir / PROFILE_FILENAME
    uri_path = args.output_dir / "uas-tool-setup-uri.txt"
    qr_path = args.output_dir / "uas-tool-setup.png"
    profile_path.write_bytes(profile)
    uri_path.write_text(uri + "\n", encoding="utf-8")
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=12, border=4)
    qr.add_data(uri)
    qr.make(fit=True)
    qr.make_image(fill_color="black", back_color="white").save(qr_path)
    print(f"Profile: {profile_path}")
    print(f"QR URI:  {uri_path}")
    print(f"QR PNG:  {qr_path}")
    print("Publishing password included in profile." if password is not None
          else "No publishing password included.")


if __name__ == "__main__":
    main()
