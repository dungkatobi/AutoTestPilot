"""OpenAPI 3.x / Swagger 2.0 (JSON/YAML) and manual endpoint parser."""

import json
import re
from typing import Any, Optional

import yaml

from app.models.schemas import APISpecFormat, EndpointSpec

HTTP_METHODS = ("get", "post", "put", "patch", "delete", "options", "head")


class OpenAPIParseError(ValueError):
    """Raised when an API specification cannot be parsed into endpoints."""


def _resolve_ref(doc: dict[str, Any], ref: str) -> dict[str, Any]:
    """Resolve a local JSON pointer ($ref) inside the spec document."""
    if not ref.startswith("#/"):
        return {}
    current: Any = doc
    for part in ref[2:].split("/"):
        unescaped = part.replace("~1", "/").replace("~0", "~")
        if isinstance(current, dict) and unescaped in current:
            current = current[unescaped]
        else:
            return {}
    return current if isinstance(current, dict) else {}


def _deref_dict(doc: dict[str, Any], item: Any) -> dict[str, Any]:
    if not isinstance(item, dict):
        return {}
    if "$ref" in item and isinstance(item["$ref"], str):
        resolved = _resolve_ref(doc, item["$ref"])
        merged = {**resolved, **{k: v for k, v in item.items() if k != "$ref"}}
        return merged
    return item


def _extract_base_url(doc: dict[str, Any]) -> Optional[str]:
    # OpenAPI 3.x
    servers = doc.get("servers")
    if isinstance(servers, list) and servers:
        first = servers[0]
        if isinstance(first, dict) and isinstance(first.get("url"), str):
            url = first["url"].strip()
            if url:
                return url

    # Swagger 2.0
    host = doc.get("host")
    if isinstance(host, str) and host.strip():
        schemes = doc.get("schemes")
        scheme = schemes[0] if isinstance(schemes, list) and schemes else "https"
        base_path = doc.get("basePath") or ""
        if base_path and not str(base_path).startswith("/"):
            base_path = f"/{base_path}"
        return f"{scheme}://{host.strip()}{base_path}".rstrip("/")

    return None


def _parse_openapi_dict(doc: dict[str, Any]) -> tuple[list[EndpointSpec], Optional[str]]:
    paths = doc.get("paths")
    if not isinstance(paths, dict) or not paths:
        raise OpenAPIParseError("OpenAPI/Swagger specification contains no 'paths' definitions.")

    base_url = _extract_base_url(doc)
    endpoints: list[EndpointSpec] = []

    for path, path_item in paths.items():
        if not isinstance(path_item, dict):
            continue
        path_item = _deref_dict(doc, path_item)
        path_params = path_item.get("parameters") or []

        for method in HTTP_METHODS:
            op = path_item.get(method)
            if not isinstance(op, dict):
                continue

            merged_params: list[dict[str, Any]] = []
            seen_param_keys: set[tuple[str, str]] = set()
            for raw_p in [*(op.get("parameters") or []), *path_params]:
                p = _deref_dict(doc, raw_p)
                if not p:
                    continue
                key = (str(p.get("name", "")), str(p.get("in", "")))
                if key not in seen_param_keys:
                    seen_param_keys.add(key)
                    merged_params.append(p)

            # OpenAPI 3.x requestBody
            request_body: Optional[dict[str, Any]] = None
            if "requestBody" in op and isinstance(op["requestBody"], dict):
                request_body = _deref_dict(doc, op["requestBody"])
            else:
                # Swagger 2.0 body parameter fallback
                body_params = [p for p in merged_params if p.get("in") == "body"]
                if body_params:
                    request_body = {
                        "required": bool(body_params[0].get("required", False)),
                        "schema": body_params[0].get("schema", {}),
                    }
                    merged_params = [p for p in merged_params if p.get("in") != "body"]

            raw_responses = op.get("responses") or {}
            responses: dict[str, Any] = {}
            if isinstance(raw_responses, dict):
                for status_code, resp_obj in raw_responses.items():
                    responses[str(status_code)] = _deref_dict(doc, resp_obj)

            endpoints.append(
                EndpointSpec(
                    method=method.upper(),
                    path=str(path),
                    summary=op.get("summary"),
                    description=op.get("description"),
                    parameters=merged_params,
                    request_body=request_body,
                    responses=responses,
                )
            )

    if not endpoints:
        raise OpenAPIParseError("No HTTP operations found under 'paths' in the specification.")

    return endpoints, base_url


def _parse_manual_spec(raw_spec: str) -> tuple[list[EndpointSpec], Optional[str]]:
    text = raw_spec.strip()
    if not text:
        raise OpenAPIParseError("Manual endpoint specification cannot be empty.")

    # Try JSON or YAML list/object first
    try:
        parsed = yaml.safe_load(text)
    except yaml.YAMLError:
        parsed = None

    if isinstance(parsed, dict):
        if "paths" in parsed:
            return _parse_openapi_dict(parsed)
        if "endpoints" in parsed and isinstance(parsed["endpoints"], list):
            parsed = parsed["endpoints"]
        elif "method" in parsed and "path" in parsed:
            parsed = [parsed]

    if isinstance(parsed, list):
        endpoints: list[EndpointSpec] = []
        for item in parsed:
            if not isinstance(item, dict) or "method" not in item or "path" not in item:
                continue
            endpoints.append(
                EndpointSpec(
                    method=str(item["method"]).strip().upper(),
                    path=str(item["path"]).strip(),
                    summary=item.get("summary"),
                    description=item.get("description"),
                    parameters=item.get("parameters") or [],
                    request_body=item.get("request_body"),
                    responses=item.get("responses") or {},
                )
            )
        if endpoints:
            return endpoints, None

    # Fallback: line-by-line format e.g. "POST /api/login - Authenticate user"
    line_pattern = re.compile(
        r"^(GET|POST|PUT|PATCH|DELETE|OPTIONS|HEAD)\s+(/\S*)(?:\s*[-:]\s*(.+))?$",
        re.IGNORECASE,
    )
    endpoints = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        match = line_pattern.match(line)
        if match:
            method, path, summary = match.groups()
            endpoints.append(
                EndpointSpec(
                    method=method.upper(),
                    path=path,
                    summary=summary.strip() if summary else None,
                )
            )

    if not endpoints:
        raise OpenAPIParseError(
            "Could not parse manual endpoints. Provide JSON/YAML endpoint objects or lines like 'GET /api/users - List users'."
        )
    return endpoints, None


def parse_api_spec(
    raw_spec: str,
    spec_format: APISpecFormat,
) -> tuple[list[EndpointSpec], Optional[str]]:
    """Parse an OpenAPI 3.x / Swagger 2.0 JSON/YAML or manual spec into EndpointSpec list."""
    text = (raw_spec or "").strip()
    if not text:
        raise OpenAPIParseError("API specification content cannot be empty.")

    if spec_format == "manual":
        return _parse_manual_spec(text)

    if spec_format == "openapi_json":
        try:
            doc = json.loads(text)
        except json.JSONDecodeError as exc:
            raise OpenAPIParseError(f"Invalid JSON in OpenAPI spec: {exc}") from exc
    elif spec_format == "openapi_yaml":
        try:
            doc = yaml.safe_load(text)
        except yaml.YAMLError as exc:
            raise OpenAPIParseError(f"Invalid YAML in OpenAPI spec: {exc}") from exc
    else:
        raise OpenAPIParseError(f"Unsupported spec_format: {spec_format}")

    if not isinstance(doc, dict):
        raise OpenAPIParseError("OpenAPI/Swagger specification must parse to a JSON/YAML object.")

    return _parse_openapi_dict(doc)
