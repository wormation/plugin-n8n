# /// script
# dependencies = ["PyYAML==6.0.3", "jsonschema==4.26.0"]
# ///
"""Extract factual wire constraints only. Never embed n8n source, examples or descriptions."""

import argparse
import hashlib
import json
import subprocess
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import yaml
from jsonschema import Draft4Validator

URL = "https://n8n-openapi-dfb.pages.dev/v1/openapi.yml"
DIGEST = "d75a983adb1c18b5409daa3b5db5118e262e6e6c16f0776a91364b778a340c68"


class OpenApiLoader(yaml.SafeLoader):
    """OpenAPI uses YAML 1.2: 'off' is a string in redactionEnforcement.floor."""


def boolean(loader, node):
    if node.value.lower() in ("true", "false"):
        return loader.construct_yaml_bool(node)
    return node.value


OpenApiLoader.add_constructor("tag:yaml.org,2002:bool", boolean)


def extract(source, *, verify_lookups=True):
    if hashlib.sha256(source).hexdigest() != DIGEST:
        raise SystemExit(
            "OpenAPI changed. Review the diff, scope and safety rules before changing the pin."
        )
    spec = yaml.load(source, Loader=OpenApiLoader)

    def resolve(x):
        if "$ref" in x:
            return resolve(
                spec["components"][x["$ref"].split("/")[2]][x["$ref"].split("/")[-1]]
            )
        return x

    def shape(x, depth=0):
        if depth > 12:
            raise ValueError("review recursive request schema")
        x = resolve(x)
        out = {
            k: v
            for k, v in x.items()
            if k
            in (
                "type",
                "format",
                "nullable",
                "enum",
                "required",
                "minLength",
                "maxLength",
                "minimum",
                "maximum",
                "minItems",
                "maxItems",
                "pattern",
                "readOnly",
            )
        }
        for key in ("oneOf", "allOf", "anyOf"):
            if key in x:
                out[key] = [shape(v, depth + 1) for v in x[key]]
        if "properties" in x:
            out["properties"] = {
                k: shape(v, depth + 1) for k, v in x["properties"].items()
            }
        if "items" in x:
            out["items"] = shape(x["items"], depth + 1)
        if x.get("additionalProperties") is False:
            out["closed"] = True
        return out

    rows = {}
    for path, methods in spec["paths"].items():
        for method, operation in methods.items():
            action = operation["operationId"]
            assert action not in rows and "security" not in operation
            row = {
                "method": method.upper(),
                "path": path,
                "tag": operation["tags"][0],
                "scope": operation.get("x-required-scope", ""),
                "params": [],
            }
            if operation.get("deprecated"):
                row["deprecated"] = True
            row["errors"] = [
                code for code in operation["responses"] if not code.startswith("2")
            ]
            for entry in map(resolve, operation.get("parameters", [])):
                row["params"].append(
                    [
                        entry["in"],
                        entry["name"],
                        entry.get("required", False),
                        shape(entry["schema"]),
                    ]
                )
            if body := operation.get("requestBody"):
                (media,) = body["content"]
                row.update(
                    media=media,
                    required=body.get("required", False),
                    body=shape(body["content"][media]["schema"]),
                )
            for code, reply in operation["responses"].items():
                if code.startswith("2"):
                    content = resolve(reply).get("content", {})
                    row["status"] = int(code)
                    if content:
                        (media,) = content
                        row["response"] = media
                        output = resolve(content[media].get("schema", {}))
                        variants_ = output.get("oneOf", output.get("anyOf", [output]))
                        row["shapes"] = list(
                            dict.fromkeys(
                                resolve(v).get("type", "JSON") for v in variants_
                            )
                        )
                        if (
                            output.get("properties", {}).get("data", {}).get("type")
                            == "array"
                        ):
                            row["list"] = True
            rows[action] = row
    assert len(spec["paths"]) == 142 and len(rows) == 227
    assert sum(bool(row["scope"]) for row in rows.values()) == 225
    assert (
        sum(any(p[0] == "header" for p in row["params"]) for row in rows.values()) == 51
    )
    if verify_lookups:
        from catalog import build

        forms, _ = build()

        # Validate frozen requests against the source schemas, independently of
        # the Rust validator and the form generator's parameter selection.
        for wire in map(json.loads, Path("wire.jsonl").read_text().splitlines()):
            action = wire["config"]["operation"]
            row = rows[action]
            operation = spec["paths"][row["path"]][row["method"].lower()]
            if wire["body"] is not None:
                body = operation["requestBody"]["content"]["application/json"]["schema"]
                validator = Draft4Validator(
                    {"components": spec["components"], "allOf": [body]}
                )
                for problem in validator.iter_errors(wire["body"]):
                    raise ValueError(
                        f"{action} at {problem.json_path}: {problem.message}"
                    )
            else:
                assert not row.get("required"), action
            query = parse_qs(
                urlsplit(wire["path"]).query,
                keep_blank_values=True,
                strict_parsing=True,
            )
            assert query.keys() <= {
                name for loc, name, _, _ in row["params"] if loc == "query"
            }, action
            for loc, name, required, schema in row["params"]:
                if loc == "query":
                    assert not required or name in query, action
                    if name in query:
                        (value,) = query[name]
                        if schema.get("type") in ("boolean", "number", "integer"):
                            value = json.loads(value)
                        Draft4Validator(schema).validate(value)
                elif loc == "header":
                    Draft4Validator(schema).validate(wire["headers"][name.lower()])

        def variants(node):
            node = resolve(node)
            if "oneOf" in node:
                for part in node["oneOf"]:
                    yield from variants(part)
            else:
                yield node

        for _, form in forms.values():
            for name, route in form.get("lookups", {}).items():
                path = route["path"].replace("{branchRepositoryId}", "{repositoryId}")
                operation = spec["paths"][path]["get"]
                row = rows[operation["operationId"]]
                queries = set(route.get("query", {}))
                if "search" in route:
                    queries.add(route["search"])
                if "page" in route:
                    queries.add(route["page"]["cursor"])
                assert queries <= {
                    n for loc, n, _, _ in row["params"] if loc == "query"
                }, name
                result = resolve(
                    operation["responses"]["200"]["content"]["application/json"][
                        "schema"
                    ]
                )
                if "page" in route:
                    assert "nextCursor" in result["properties"], name
                array = (
                    resolve(result["properties"][route["items"][1:]])
                    if route["items"]
                    else result
                )
                for item in variants(array["items"]):
                    for field in [route["value"], route["detail"], *route["label"]]:
                        assert field[1:] in item["properties"], (path, field)
    return "".join(
        json.dumps({k: v}, separators=(",", ":")) + "\n" for k, v in rows.items()
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--schema", type=Path, help="Local copy of the pinned YAML (default: fetch)"
    )
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    data = (
        args.schema.read_bytes()
        if args.schema
        else subprocess.check_output(["curl", "-fsSL", URL])
    )
    output = Path("operations.jsonl")
    text = extract(data, verify_lookups=not args.write)
    if args.write:
        output.write_text(text)
    elif output.read_text() != text:
        raise SystemExit("operations.jsonl does not match pinned OpenAPI")
    print("Verified 227 operations and schema digest", DIGEST)
