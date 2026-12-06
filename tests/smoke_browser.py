"""Minimal browser stand-in for exercising the frozen app's hosted UI in CI."""

import json
import os
import sys
import urllib.request
from pathlib import Path


def main() -> None:
    url = next(arg.removeprefix("--app=") for arg in sys.argv[1:] if arg.startswith("--app="))
    if not url.startswith("http://127.0.0.1:"):
        raise ValueError("Expected the local Minify server")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(url, timeout=20) as response:
        page = response.read()
    if len(page) < 1000 or b"<!doctype html" not in page.lower():
        raise RuntimeError("The bundled UI was not served")

    def api(method: str):
        request = urllib.request.Request(
            url.rsplit("/", 1)[0] + "/api",
            data=json.dumps({"method": method}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with opener.open(request, timeout=20) as response:
            payload = json.load(response)
        if "error" in payload:
            raise RuntimeError(payload["error"])
        return payload["result"]

    version = api("get_version")
    settings = api("get_settings")
    if not version or not any(item.get("key") == "locale" for item in settings["schema"]):
        raise RuntimeError("The bundled application API or settings are unavailable")

    Path(os.environ["MINIFY_SMOKE_RESULT"]).write_text(
        json.dumps({"page_bytes": len(page), "version": version}), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
