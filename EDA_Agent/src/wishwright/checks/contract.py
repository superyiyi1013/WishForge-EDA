"""最小 JSON 契约校验器（stdlib，无 jsonschema 依赖）。

支持 schemas/ 中使用的关键字：type（含类型数组）、required、properties、enum、items、
minItems、minimum。返回错误列表；空列表即通过。结构先于语义把关。
"""
import json
from pathlib import Path

from ..paths import SCHEMA_DIR

_TYPE_MAP = {
    "object": dict, "array": list, "string": str,
    "integer": int, "number": (int, float), "boolean": bool, "null": type(None),
}


def load_schema(name: str) -> dict:
    p = SCHEMA_DIR / f"{name}.schema.json"
    return json.loads(p.read_text(encoding="utf-8"))


def _type_ok(value, t) -> bool:
    if isinstance(t, list):
        return any(_type_ok(value, x) for x in t)
    py = _TYPE_MAP.get(t)
    if py is None:
        return True
    if t == "integer" and isinstance(value, bool):
        return False
    if t == "number" and isinstance(value, bool):
        return False
    return isinstance(value, py)


def validate(obj, schema: dict, path: str = "$") -> list[str]:
    errors: list[str] = []
    t = schema.get("type")
    if t is not None and not _type_ok(obj, t):
        errors.append(f"{path}: 类型应为 {t}，实际 {type(obj).__name__}")
        return errors
    if "enum" in schema and obj not in schema["enum"]:
        errors.append(f"{path}: 值 {obj!r} 不在枚举 {schema['enum']}")
    if isinstance(obj, dict):
        for key in schema.get("required", []):
            if key not in obj:
                errors.append(f"{path}: 缺必填字段 '{key}'")
        props = schema.get("properties", {})
        for key, sub in props.items():
            if key in obj:
                errors.extend(validate(obj[key], sub, f"{path}.{key}"))
    if isinstance(obj, list):
        if "minItems" in schema and len(obj) < schema["minItems"]:
            errors.append(f"{path}: 元素数 {len(obj)} < minItems {schema['minItems']}")
        if "items" in schema:
            for i, item in enumerate(obj):
                errors.extend(validate(item, schema["items"], f"{path}[{i}]"))
    if isinstance(obj, (int, float)) and not isinstance(obj, bool):
        if "minimum" in schema and obj < schema["minimum"]:
            errors.append(f"{path}: 值 {obj} < minimum {schema['minimum']}")
    return errors


def validate_file(path: Path, schema_name: str) -> list[str]:
    obj = json.loads(Path(path).read_text(encoding="utf-8"))
    return validate(obj, load_schema(schema_name))