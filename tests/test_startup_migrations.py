from unittest.mock import Mock

import pytest
from core import base, fs, log, migrations


@pytest.fixture
def migration_environment(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(base, "FROZEN", True)
    monkeypatch.setattr(base, "base_dir", str(tmp_path))
    monkeypatch.setattr(base, "rescomp_override_dir", "config/rescomproot")
    monkeypatch.setattr(log, "write_warning", Mock())
    legacy_bin = tmp_path / "bin"
    legacy_rescomp = legacy_bin / "rescomproot"
    legacy_rescomp.mkdir(parents=True)
    (legacy_rescomp / "compiler.dll").write_bytes(b"compiler")
    migration = migrations.Migrations.__new__(migrations.Migrations)
    return migration, legacy_bin, legacy_rescomp, tmp_path / "config" / "rescomproot"


def test_failed_compiler_migration_keeps_original_files(migration_environment, monkeypatch):
    migration, legacy_bin, legacy_rescomp, target = migration_environment
    (legacy_bin / "settings.json").write_text("keep", encoding="utf-8")
    # fs.move_path can report an error internally and return without moving.
    monkeypatch.setattr(fs, "move_path", lambda src, dst: None)

    migration._migrate_rescomproot_and_bin()

    assert (legacy_rescomp / "compiler.dll").read_bytes() == b"compiler"
    assert (legacy_bin / "settings.json").read_text(encoding="utf-8") == "keep"
    assert not target.exists()
    log.write_warning.assert_called_once()


def test_compiler_migration_preserves_other_bin_assets(migration_environment):
    migration, legacy_bin, legacy_rescomp, target = migration_environment
    (legacy_bin / "settings.json").write_text("keep", encoding="utf-8")

    migration._migrate_rescomproot_and_bin()

    assert (target / "compiler.dll").read_bytes() == b"compiler"
    assert not legacy_rescomp.exists()
    assert (legacy_bin / "settings.json").read_text(encoding="utf-8") == "keep"


def test_compiler_migration_removes_only_empty_legacy_bin(migration_environment):
    migration, legacy_bin, legacy_rescomp, target = migration_environment

    migration._migrate_rescomproot_and_bin()

    assert (target / "compiler.dll").read_bytes() == b"compiler"
    assert not legacy_rescomp.exists()
    assert not legacy_bin.exists()


def test_existing_compiler_preserves_legacy_files(migration_environment):
    migration, legacy_bin, legacy_rescomp, target = migration_environment
    target.mkdir(parents=True)
    (target / "compiler.dll").write_bytes(b"current")
    (legacy_bin / "settings.json").write_text("keep", encoding="utf-8")

    migration._migrate_rescomproot_and_bin()

    assert (target / "compiler.dll").read_bytes() == b"current"
    assert (legacy_rescomp / "compiler.dll").read_bytes() == b"compiler"
    assert (legacy_bin / "settings.json").read_text(encoding="utf-8") == "keep"
    log.write_warning.assert_called_once()


def test_partial_migration_preserves_original_after_restart(migration_environment, monkeypatch):
    migration, legacy_bin, legacy_rescomp, target = migration_environment

    def partial_move(src, dst):
        target.mkdir(parents=True)
        (target / "partial.dll").write_bytes(b"partial")

    monkeypatch.setattr(fs, "move_path", partial_move)
    migration._migrate_rescomproot_and_bin()
    migration._migrate_rescomproot_and_bin()

    assert (legacy_rescomp / "compiler.dll").read_bytes() == b"compiler"
    assert (target / "partial.dll").read_bytes() == b"partial"
    assert legacy_bin.exists()
