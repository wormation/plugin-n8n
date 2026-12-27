"""Verify the offline inventory and the credential-free example configurations."""

import argparse
import json
import re
import tomllib
from pathlib import Path

from catalog import (
    BLOCKED,
    LIMIT_EXAMPLE,
    POLICY_EXAMPLE,
    RESTRICTED,
    ROWS,
    RULES_EXAMPLE,
    build,
)


def check_release(tag):
    version = tomllib.loads(Path("manifest.toml").read_text())["version"]
    if tag != f"v{version}":
        raise SystemExit("Tag must match manifest.toml")
    # The icon patches and v1.0.0 field help retain the reviewed API scope.
    blocked, restricted = set(), set()
    if tag in {"v0.1.0", "v0.1.1", "v0.1.2", "v1.0.0"}:
        blocked = {
            "importPackage",
            "importPackageSelection",
            "exportPackage",
            "createUser",
            "getLogStreamingDestinations",
            "getLogStreamingDestination",
        }
        restricted = {
            "getOtelSettings",
            "updateLdapConfiguration",
            "createCredential",
            "updateCredential",
            "updateSamlConfiguration",
            "setOidcConfiguration",
            "createPromotionProvider",
            "updatePromotionProvider",
            "createLogStreamingDestination",
            "updateLogStreamingDestination",
            "deleteLogStreamingDestination",
            "testOtelTrace",
            "updateOtelSettings",
            "updatePackage",
            "uninstallPackage",
            "getPromotionProviderRepositoryBranches",
        }
    if BLOCKED.keys() != blocked or RESTRICTED.keys() != restricted:
        raise SystemExit(f"Review the changed API coverage before releasing {tag}")


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--release", metavar="TAG", help="Enforce release coverage")
args = parser.parse_args()
if args.release is not None:
    check_release(args.release)

forms, plans = build()
assert len(plans) + len(BLOCKED) == len(ROWS) == 227
assert set(RESTRICTED) <= plans.keys()
assert not plans.keys() & BLOCKED.keys()
assert len([op for op in ROWS.values() if op.get("deprecated")]) == 3
wire = [json.loads(line) for line in Path("wire.jsonl").read_text().splitlines()]
assert {r["config"]["operation"] for r in wire} == plans.keys() and len(wire) == len(
    plans
)
for row in wire:
    op = row["config"]["operation"]
    contract = ROWS[op]
    assert (
        row["method"] == contract["method"] and row["status"] == contract["status"]
    ), op
    assert row["kind"] == plans[op]["kind"] and row["empty"] == (
        "response" not in contract
    ), op
    assert re.fullmatch(
        re.sub(r"\{\w+\}", "[^/]+", contract["path"]), row["path"].split("?")[0]
    ), op
    assert ("idempotency-key" in row["headers"]) == any(
        p[0] == "header" for p in contract["params"]
    ), op
readme = Path("README.md").read_text()
for kind, (_, form) in forms.items():
    fields = {i["name"]: i for i in form["fields"]}
    assert {"credential", "baseUrl", "apiKey", "api_key"}.isdisjoint(fields)
    for key, field in fields.items():
        if field["type"] == "code":
            assert field.get("description", "").strip(), (kind, key)
    if kind in ("n8n.policies", "n8n.limits"):
        if kind == "n8n.policies":
            field = fields["rules"]
            examples = [RULES_EXAMPLE]
            operations = {
                prefix + target + suffix
                for target in ("NodeType", "CredentialType")
                for prefix, suffix in (
                    ("put", "InstancePolicy"),
                    ("put", "ProjectPolicy"),
                    ("create", "PolicyDocument"),
                    ("update", "PolicyDocument"),
                )
            }
        else:
            field = fields["payload"]
            examples = [LIMIT_EXAMPLE, POLICY_EXAMPLE]
            operations = {"putProjectExecutionLimit"}
        assert set(field["showIf"]["operation"]) == operations
        assert field["type"] == "code" and field["required"] and "default" not in field
        assert field["expression"] and field["jsonTemplate"]
        assert field["placeholder"] == examples[0]
        for example in examples:
            assert example in field["description"] and example in readme
            json.loads(example)
    for key, route in form.get("lookups", {}).items():
        parents = re.findall(r"\{(\w+)\}", route["path"])
        parents.extend(
            q["field"] for q in route.get("query", {}).values() if "field" in q
        )
        for parent in parents:
            assert set(fields[key]["showIf"]["operation"]) <= set(
                fields[parent]["showIf"]["operation"]
            ), (kind, key, parent)
    for action in fields["operation"]["options"]:
        op = action["value"]
        plan = plans[op]
        for field in plan["inputs"]:
            assert op in fields[field["key"]]["showIf"]["operation"], op
        if plan["method"] == "DELETE":
            assert fields[plan["confirm"]]["confirmationFor"] == "operation", op
for sample in json.loads(Path("examples.json").read_text()):
    config = sample["config"]
    op = config["operation"]
    plan = plans[op]
    assert plan["kind"] == sample["kind"] and plan["resource"] == config["resource"]
    form = forms[plan["kind"]][1]
    visible = {
        f["name"]
        for f in form["fields"]
        if op in f.get("showIf", {}).get("operation", [op])
    }
    assert (
        config.keys() <= visible
        and "credential" not in config
        and plan.get("confirm") not in config
    )
print(
    f"Verified {len(wire)} wire fixtures, {len(BLOCKED)} blocked operations and example fields"
)
