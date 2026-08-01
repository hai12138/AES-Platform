"""Public contract schema tests: load, valid examples pass, invalid examples fail."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from jsonschema import Draft202012Validator

EXPECTED_SCHEMA_COUNT = 21


def _schema_files(root: Path) -> list[Path]:
    return sorted((root / "schemas").glob("*.schema.yaml"))


@pytest.fixture(scope="module")
def schema_files(repo_root: Path) -> list[Path]:
    return _schema_files(repo_root)


def test_expected_schema_count(schema_files: list[Path]) -> None:
    assert len(schema_files) == EXPECTED_SCHEMA_COUNT


@pytest.mark.parametrize("schema_file", _schema_files(Path(__file__).resolve().parents[2]))
def test_schema_loads_and_examples_validate(schema_file: Path) -> None:
    schema = yaml.safe_load(schema_file.read_text(encoding="utf-8"))
    assert isinstance(schema, dict), f"{schema_file.name} is not a mapping"
    Draft202012Validator.check_schema(schema)  # raises on invalid schema
    base = schema_file.name[: -len(".schema.yaml")]
    validator = Draft202012Validator(schema)

    valid_path = schema_file.parent / "examples" / "valid" / f"{base}.yaml"
    assert valid_path.exists(), f"missing valid example for {schema_file.name}"
    valid = yaml.safe_load(valid_path.read_text(encoding="utf-8"))
    errors = list(validator.iter_errors(valid))
    assert not errors, f"valid example rejected for {schema_file.name}: {errors[:3]}"

    invalid_path = schema_file.parent / "examples" / "invalid" / f"{base}.yaml"
    assert invalid_path.exists(), f"missing invalid example for {schema_file.name}"
    invalid = yaml.safe_load(invalid_path.read_text(encoding="utf-8"))
    errors = list(validator.iter_errors(invalid))
    assert errors, f"invalid example accepted for {schema_file.name}"


def test_schema_required_fields(repo_root: Path) -> None:
    """Every schema must declare at least one required field (a real contract)."""
    for schema_file in _schema_files(repo_root):
        schema = yaml.safe_load(schema_file.read_text(encoding="utf-8"))
        assert schema.get("required"), f"{schema_file.name} declares no required fields"
