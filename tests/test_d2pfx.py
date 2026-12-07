"""Unit tests for the D2PFX plugin's pure helpers: mod flattening (group preservation)
and the hero assets folder loader."""

import base64
import json
import os

import pytest

from plugins.d2pfx import hero_assets
from plugins.d2pfx.data import flatten_mods

# 1x1 transparent PNG
PNG_1PX = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
)

GROUPED = {
    "groups": [
        {
            "id": "alchemist",
            "name": "Alchemist",
            "mods": [
                {"name": "Alchemist Radiance Blades", "links": [{"type": "author", "url": "Ромчик"}]},
            ],
        },
        {
            "id": "bane",
            "name": "Bane",
            "mods": [
                {"name": "Bane Origin of the Unmaking"},
                {
                    "name": "Bane Another Look",
                    "links": [{"type": "author", "url": "a"}, {"type": "author", "url": "b"}],
                },
            ],
        },
        {"id": "axe", "name": "Axe", "mods": []},
    ]
}

FLAT = [
    {"name": "Bare Brewmaster"},
    {"name": ""},
]  # empty name still a mod per catalog semantics? dropped? (see assertion)


def test_flatten_grouped_keeps_group():
    mods = flatten_mods(GROUPED)
    assert [m["name"] for m in mods] == [
        "Alchemist Radiance Blades",
        "Bane Origin of the Unmaking",
        "Bane Another Look",
    ]
    assert {m["_group"] for m in mods} == {"Alchemist", "Bane"}
    assert {m["_groupId"] for m in mods} == {"alchemist", "bane"}
    by_name = {m["name"]: m for m in mods}
    assert by_name["Bane Origin of the Unmaking"]["_groupId"] == "bane"


def test_flatten_group_author_extraction_preserved():
    mods = flatten_mods(GROUPED)
    by_name = {m["name"]: m for m in mods}
    assert by_name["Alchemist Radiance Blades"]["author"] == "Ромчик"
    assert by_name["Bane Another Look"]["author"] == ["a", "b"]


def test_flatten_flat_list_has_null_groups():
    mods = flatten_mods([{"name": "Bare Brewmaster"}])
    assert mods[0]["_group"] is None
    assert mods[0]["_groupId"] is None


def test_normalized_key():
    assert hero_assets.normalized_key("Anti-Mage") == "antimage"
    assert hero_assets.normalized_key("Nature's Prophet") == "naturesprophet"
    assert hero_assets.normalized_key("  Chaos   Knight ") == "chaosknight"


def _write_hero(root, folder, json_payload=None, image=True, json_name="config.json"):
    """Write a hero folder the way the bundled dataset is shipped: config.json with a BOM, {"hero": ...}."""
    folder_path = root / folder
    folder_path.mkdir(parents=True)
    if image:
        (folder_path / "portrait.png").write_bytes(PNG_1PX)
    if json_payload is not None:
        payload = json_payload.encode("utf-8") if isinstance(json_payload, str) else json_payload
        with open(folder_path / json_name, "wb") as f:
            if isinstance(json_payload, str):
                f.write(b"\xef\xbb\xbf" + payload)  # UTF-8 BOM, as in the real assets
            else:
                f.write(payload)


def test_scan_matches_json_name(tmp_path):
    _write_hero(tmp_path, "Axe", '{"hero":  "Anti-Mage"}')  # json wins over folder name
    _write_hero(tmp_path, "Chaos Knight", '{"hero":  "Chaos Knight"}')
    assets = hero_assets._scan(str(tmp_path))
    assert "antimage" in assets
    assert assets["antimage"]["name"] == "Anti-Mage"
    assert assets["antimage"]["image"].startswith("data:image/png;base64,")
    assert "chaosknight" in assets


def test_scan_aliases_centaur_warrunner(tmp_path):
    _write_hero(tmp_path, "Centaur Warrunner", '{"hero":  "Centaur Warrunner"}')
    assets = hero_assets._scan(str(tmp_path))
    assert "centaur" in assets, "the catalog calls the hero Centaur; the alias must attach the portrait"
    assert "centaurwarrunner" in assets
    assert assets["centaur"] is assets["centaurwarrunner"]


def test_scan_falls_back_to_folder_name(tmp_path):
    _write_hero(tmp_path, "Custom Guy", "not json at all")
    _write_hero(tmp_path, "NoJson", None)
    assets = hero_assets._scan(str(tmp_path))
    assert "customguy" in assets
    assert assets["customguy"]["name"] == "Custom Guy"
    assert "nojson" in assets


def test_scan_skips_folders_without_images(tmp_path):
    _write_hero(tmp_path, "NoImage", '{"hero":  "Axe"}', image=False)
    assert hero_assets._scan(str(tmp_path)) == {}


def test_asset_keys_both_directions():
    assert hero_assets.asset_keys("Centaur Warrunner") == {"centaurwarrunner", "centaur"}
    assert hero_assets.asset_keys("Centaur") == {"centaur", "centaurwarrunner"}
    assert hero_assets.asset_keys("Nature's Prophet") == {"naturesprophet"}


def test_get_hero_assets_via_env(tmp_path, monkeypatch):
    _write_hero(tmp_path, "Axe", '{"hero":  "Axe"}')
    monkeypatch.setenv("MINIFY_HERO_ASSETS_DIR", str(tmp_path))
    monkeypatch.setattr(hero_assets, "_cache", {"at": 0.0, "key": None, "result": None})
    result = hero_assets.get_hero_assets()
    assert result["found"] is True
    assert result["path"] == str(tmp_path)
    assert result["count"] == 1
    assert "axe" in result["assets"]


def test_get_hero_assets_missing_folder(tmp_path, monkeypatch):
    monkeypatch.delenv("MINIFY_HERO_ASSETS_DIR", raising=False)
    monkeypatch.setenv("MINIFY_HERO_ASSETS_DIR", str(tmp_path / "nope"))
    # config lookup should return the default ("" -> fall through to candidates),
    # and neither base_dir nor cwd should contain "hero assets" in this isolated tmp root
    monkeypatch.setattr(hero_assets, "_cache", {"at": 0.0, "key": None, "result": None})
    import core.base as base

    monkeypatch.setattr(base, "base_dir", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    result = hero_assets.get_hero_assets()
    assert result == {"path": None, "assets": {}, "count": 0, "found": False}
