"""Public contract schema validation."""

from __future__ import annotations

from pathlib import Path

import yaml
from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError

EXPECTED_SCHEMA_COUNT = 21


def load_schema(path: Path) -> dict:
    """Load a YAML JSON Schema and verify it is a valid draft 2020-12 schema."""
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path.name}: schema must be a mapping")
    Draft202012Validator.check_schema(data)
    return data


def validate_schemas(root: Path) -> list[str]:
    """Return a list of validation errors (empty when every contract holds)."""
    errors: list[str] = []
    schema_dir = root / "schemas"
    schema_files = sorted(schema_dir.glob("*.schema.yaml"))
    if len(schema_files) != EXPECTED_SCHEMA_COUNT:
        errors.append(
            f"expected {EXPECTED_SCHEMA_COUNT} public schemas, found {len(schema_files)}"
        )

    for schema_file in schema_files:
        try:
            schema = load_schema(schema_file)
        except (yaml.YAMLError, SchemaError, ValueError) as exc:
            errors.append(f"{schema_file.name}: schema load failed: {exc}")
            continue

        base = schema_file.name[: -len(".schema.yaml")]
        validator = Draft202012Validator(schema)
        valid_path = schema_dir / "examples" / "valid" / f"{base}.yaml"
        invalid_path = schema_dir / "examples" / "invalid" / f"{base}.yaml"

        if not valid_path.exists():
            errors.append(f"{schema_file.name}: missing valid example {valid_path.name}")
        else:
            example = yaml.safe_load(valid_path.read_text(encoding="utf-8"))
            if not validator.is_valid(example):
                detail = "; ".join(str(e.message) for e in list(validator.iter_errors(example))[:3])
                errors.append(f"{schema_file.name}: valid example rejected ({detail})")

        if not invalid_path.exists():
            errors.append(f"{schema_file.name}: missing invalid example {invalid_path.name}")
        else:
            example = yaml.safe_load(invalid_path.read_text(encoding="utf-8"))
            if validator.is_valid(example):
                errors.append(f"{schema_file.name}: invalid example was accepted (must be rejected)")

    return errors
