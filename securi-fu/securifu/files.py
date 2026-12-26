"""The files of the website: pictures, fonts, styles and scripts, each with a version in its address."""

import hashlib
import json
import mimetypes
import re

from .config import PACKAGE, folder

SECURITY = {
    "X-Content-Type-Options": "nosniff", "Referrer-Policy": "same-origin", "Cross-Origin-Opener-Policy": "same-origin", "X-Frame-Options": "DENY",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=(), usb=(), publickey-credentials-get=(self), publickey-credentials-create=(self)"}
SHARED = ("/art/small/", "/brand/")  # Other websites may show these.
KINDS = {".js": "text/javascript", ".webmanifest": "application/manifest+json", ".woff2": "font/woff2", ".svg": "image/svg+xml", ".webp": "image/webp"}


def everything(home=None):
    """Everything below web/ in memory: address → content, type and version."""
    home, out = home or folder("web"), {}
    for path in sorted(home.rglob("*"), key=lambda path: (path.suffix == ".css", path)):
        if path.is_file() and not any(part.startswith(".") for part in path.relative_to(home).parts):
            raw = path.read_bytes()
            if path.suffix == ".css":  # Styles name their fonts and pictures with a version too, so that nothing is loaded twice.
                raw = re.sub(rb'url\("(/[^"?]+)"\)', lambda m: b'url("%s?v=%s")' % (m[1], out[m[1].decode()][2].encode()), raw)
            kind = KINDS.get(path.suffix) or mimetypes.guess_type(path.name)[0] or "application/octet-stream"
            out["/" + path.relative_to(home).as_posix()] = (raw, kind + ("; charset=utf-8" if kind.startswith(("text/", "image/svg", "application/manifest")) else ""), hashlib.sha256(raw).hexdigest()[:12])
    return out


def pages(target):
    """What Cloudflare Pages needs: all files, and the door that knows their versions. Returns how many files there are."""
    door = PACKAGE.parent / "deploy" / "cloudflare" / "pages" / "door.js"
    if not door.is_file():
        raise SystemExit("This works only in the folder of the repository, where deploy/cloudflare is.")
    found, text = everything(), door.read_text("utf-8")
    for name, value in (("FILES", {path: [version, kind, path.startswith(SHARED)] for path, (_, kind, version) in found.items()}), ("HEADERS", {**SECURITY, "Strict-Transport-Security": "max-age=31536000"})):
        if text.count(f"const {name} = {{}};") != 1:
            raise SystemExit(f"{door} has no line for {name}.")
        text = text.replace(f"const {name} = {{}};", f"const {name} = {json.dumps(value)};")
    for path, (raw, _, _) in found.items():
        file = target / path[1:]
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(raw)
    (target / "_worker.js").write_text(text, "utf-8")
    return len(found)
