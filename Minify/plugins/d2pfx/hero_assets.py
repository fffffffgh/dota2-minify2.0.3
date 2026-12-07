"""Hero portraits for the D2PFX hero grid.

The portraits ship with Minify: ``hero assets/`` at the repository root (dev) or next to
the executable (installed builds) — 8.7 MB, 127 heroes, committed to the repo. The layout::

    hero assets/
      Axe/
        axe.png                (portrait; the file name is the internal unit name, irrelevant here)
        config.json            (UTF-8 BOM; {"hero": "Axe"})
      Centaur Warrunner/
        centaur.png
        config.json            ({"hero": "Centaur Warrunner"})
      Nature's Prophet/
        furion.png
        config.json            ({"hero": "Nature's Prophet"})

The ``hero`` field of ``config.json`` (or, failing that, the folder name) is matched against
the catalog's hero list by letters only ("Anti-Mage", "anti_mage" and "Anti Mage" are the same
hero). The only display name that differs between this dataset and the catalog is
``Centaur Warrunner`` (asset) == ``Centaur`` (catalog); it is aliased in
:data:`_KEY_ALIASES`. ``scripts/build.py`` packages this folder into the release next to
``Minify.exe`` so installed builds find it via ``base_dir``.

A custom portraits folder can be used instead of the bundled one via the
``d2pfx_hero_assets_path`` setting or ``MINIFY_HERO_ASSETS_DIR``.

Resolution order for the folder:

1. the ``d2pfx_hero_assets_path`` setting (absolute, or relative to the cwd),
2. ``MINIFY_HERO_ASSETS_DIR`` environment variable,
3. ``<base_dir>/hero assets`` (repo root in dev / next to the executable),
4. ``<bundle_dir>/hero assets`` (inside the frozen bundle),
5. ``<cwd>/hero assets``.
"""

import base64
import json
import mimetypes
import os
import re
import threading
import time

from core import base, config, log

_IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg")
# Letters-only keys that must resolve to the same catalog hero.
# The catalog calls Centaur, the dataset (and the game) call him Centaur Warrunner.
_KEY_ALIASES = {
    "centaurwarrunner": "centaur",
}


def asset_keys(name: str) -> set[str]:
    """Letters-only key of a hero name, plus all known aliases for it."""
    key = normalized_key(name)
    keys = {key}
    alias = _KEY_ALIASES.get(key)
    if alias:
        keys.add(alias)
    # also support names that are themselves aliases (defensive)
    keys |= {k for k, v in _KEY_ALIASES.items() if v == key}
    return keys


_MAX_IMAGE_BYTES = 4 * 1024 * 1024
_MAX_JSON_BYTES = 64 * 1024
_CACHE_TTL = 60.0  # seconds; a rescan picks up added/removed portraits quickly enough
_lock = threading.Lock()
_cache = {"at": 0.0, "key": None, "result": None}


def normalized_key(text: str) -> str:
    """Letters-and-digits-only lowercase key shared with the frontend matcher."""
    return re.sub(r"[^a-z0-9]", "", str(text).lower())


def _find_name_in_json(node, depth: int = 0):
    """Best-effort hero name out of an arbitrary JSON document (string ``name`` anywhere)."""
    if depth > 4:
        return None
    if isinstance(node, dict):
        for key in ("hero", "name", "display_name", "displayName", "title", "localized_name"):
            value = node.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()
            if isinstance(value, dict):
                nested = _find_name_in_json(value, depth + 1)
                if nested:
                    return nested
        for value in node.values():
            nested = _find_name_in_json(value, depth + 1)
            if nested:
                return nested
    elif isinstance(node, list):
        for value in node:
            nested = _find_name_in_json(value, depth + 1)
            if nested:
                return nested
    return None


def _read_json_lenient(path: str):
    try:
        if os.path.getsize(path) > _MAX_JSON_BYTES:
            return None
        with open(path, "r", encoding="utf-8-sig", errors="replace") as f:
            return json.load(f)
    except Exception:
        return None


def _scan(root: str):
    assets = {}
    for entry in os.scandir(root):
        if not entry.is_dir() or entry.name.startswith((".", "_")):
            continue
        folder_name = entry.name
        image_path = None
        json_path = None
        try:
            files = list(os.scandir(entry.path))
        except OSError:
            continue
        for f in files:
            if not f.is_file():
                continue
            low = f.name.lower()
            if low.endswith(".json") and json_path is None:
                json_path = f.path
            elif low.endswith(_IMAGE_EXTENSIONS) and image_path is None:
                image_path = f.path
        if image_path is None:
            continue
        display = folder_name
        if json_path is not None:
            doc = _read_json_lenient(json_path)
            json_name = _find_name_in_json(doc) if doc is not None else None
            if json_name:
                display = json_name  # the user's config.json "hero" field is canonical
        key = normalized_key(display)
        try:
            size = os.path.getsize(image_path)
            if size > _MAX_IMAGE_BYTES:
                continue
            with open(image_path, "rb") as f:
                data = f.read()
            mime = mimetypes.guess_type(image_path)[0] or "image/webp"
            image = f"data:{mime};base64,{base64.b64encode(data).decode('ascii')}"
        except OSError:
            continue
        item = {"name": display, "image": image, "key": key, "folder": folder_name}
        for key in asset_keys(display) | asset_keys(folder_name):
            assets.setdefault(key, item)
    return assets


def resolve_hero_assets_dir():
    """Return the configured/found hero assets folder, or None."""
    configured = ""
    try:
        configured = str(config.get("d2pfx_hero_assets_path", "") or "").strip()
    except Exception:
        configured = ""

    candidates = []
    if configured:
        candidates.append(configured)
    env_dir = os.environ.get("MINIFY_HERO_ASSETS_DIR", "").strip()
    if env_dir:
        candidates.append(env_dir)
    candidates.append(os.path.join(base.base_dir, "hero assets"))
    bundle_dir = getattr(base, "bundle_dir", None)
    if bundle_dir:
        candidates.append(os.path.join(bundle_dir, "hero assets"))
    candidates.append(os.path.join(os.getcwd(), "hero assets"))

    for candidate in candidates:
        path = candidate
        if not os.path.isabs(path):
            path = os.path.abspath(path)
        if os.path.isdir(path):
            return path
    return None


def get_hero_assets():
    """Resolve and return the hero portraits, cached for a short TTL."""
    key = resolve_hero_assets_dir()
    with _lock:
        now = time.time()
        if _cache["result"] is not None and _cache["key"] == key and now - _cache["at"] < _CACHE_TTL:
            return _cache["result"]

    if key is None:
        result = {"path": None, "assets": {}, "count": 0, "found": False}
    else:
        try:
            assets = _scan(key)
        except OSError as e:
            log.write_warning(f"D2PFX: could not scan hero assets folder {key}: {e}")
            assets = {}
        # asset_keys stores aliases: count unique assets, not alias entries
        result = {"path": key, "assets": assets, "count": len({id(a) for a in assets.values()}), "found": True}

    with _lock:
        _cache.update({"at": time.time(), "key": key, "result": result})
    return result
