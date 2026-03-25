from __future__ import annotations

from pathlib import Path

from schema_architect.repository import SchemaRepository, _normalize_type


class TestNormalizeType:
    def test_strips_hash_prefix(self) -> None:
        assert _normalize_type("https://schema.org#Organization") == "Organization"

    def test_strips_slash_prefix(self) -> None:
        assert _normalize_type("https://schema.org/Organization") == "Organization"

    def test_plain_label(self) -> None:
        assert _normalize_type("Organization") == "Organization"

    def test_empty_string(self) -> None:
        assert _normalize_type("") == ""


class TestSchemaRepository:
    def test_normalize(self, schema_repo: SchemaRepository) -> None:
        assert schema_repo.normalize("https://schema.org/Organization") == "Organization"
        assert schema_repo.normalize("Organization") == "Organization"
        assert schema_repo.normalize(None) == ""

    def test_is_type_or_subtype_direct_match(self, schema_repo: SchemaRepository) -> None:
        assert schema_repo.is_type_or_subtype("Organization", {"Organization"})

    def test_is_type_or_subtype_via_ancestor(self, schema_repo: SchemaRepository) -> None:
        assert schema_repo.is_type_or_subtype("LocalBusiness", {"Organization"})

    def test_is_type_or_subtype_no_match(self, schema_repo: SchemaRepository) -> None:
        assert not schema_repo.is_type_or_subtype("Product", {"Organization"})

    def test_is_type_or_subtype_empty_type(self, schema_repo: SchemaRepository) -> None:
        assert not schema_repo.is_type_or_subtype("", {"Organization"})
        assert not schema_repo.is_type_or_subtype(None, {"Organization"})

    def test_missing_csv_returns_empty_types(self, tmp_path: Path) -> None:
        repo = SchemaRepository(tmp_path / "nonexistent")
        assert repo.types == {}
        # Direct string match still works even without hierarchy data
        assert repo.is_type_or_subtype("Organization", {"Organization"})
        # But subtype traversal is disabled (LocalBusiness won't resolve as Organization)
        assert not repo.is_type_or_subtype("LocalBusiness", {"Organization"})
