"""Refresh reviewable wire fixtures from the pinned input; never run during tests."""

from pathlib import Path
from urllib.parse import quote, urlencode

from catalog import ROWS, build, compact


def example(s):
    if "enum" in s:
        return s["enum"][0]
    for k in ("oneOf", "anyOf", "allOf"):
        if k in s:
            return example(s[k][0])
    match s.get("type"):
        case "array":
            return [example(s["items"])]
        case "object":
            return {k: example(s["properties"][k]) for k in s.get("required", [])}
        case "number" | "integer":
            return max(1, s.get("minimum", 1))
        case "boolean":
            return False
    if s.get("format") == "uuid":
        return "12345678-1234-4234-8234-123456789012"
    if s.get("format") == "uri" or "https" in s.get("pattern", ""):
        return "https://example.org"
    if s.get("pattern", "").startswith("^[0-9a-f]"):
        return "a" * 64
    if s.get("format") == "nanoid":
        return "A123456789012345"
    return "demo" * max(1, (s.get("minLength", 1) + 3) // 4)


def fixture(op, row, plan):
    config = {"resource": plan["resource"], "operation": op}
    if "confirm" in plan:
        config[plan["confirm"]] = True
    path = row["path"]
    query = {}
    headers = {"accept": "application/json"}
    body = None

    def set_field(location, name, value):
        (i,) = [
            i for i in plan["inputs"] if i["location"] == location and i["name"] == name
        ]
        if i["control"] == "code":
            value = compact(value)
        if i["control"] in ("string", "select"):
            value = str(value)
        config[i["key"]] = value

    for loc, name, required, schema in row["params"]:
        if loc == "header":
            headers["idempotency-key"] = "case-" + op
            config["idempotencyKey"] = "case-" + op
        elif loc == "path":
            val = "123" if name == "repositoryId" else example(schema)
            path = path.replace("{" + name + "}", quote(str(val), safe=""))
            set_field(loc, name, val)
        elif required:
            val = example(schema)
            if name == "filter":
                val = {
                    "filters": [{"columnName": "order", "condition": "eq", "value": 42}]
                }
            set_field(loc, name, val)
            query[name] = compact(val) if isinstance(val, dict) else val
        elif name in ("limit", "take"):
            query[name] = 25
        elif name in (
            "publishIfActive",
            "includeData",
            "redactExecutionData",
            "excludePinnedData",
            "dryRun",
            "returnData",
        ):
            query[name] = (
                "false" if name in ("publishIfActive", "includeData") else "true"
            )
    if row.get("required"):
        schema = row["body"]
        if "oneOf" in schema and "LogStreaming" in op:
            schema = schema["oneOf"][1]
        body = example(schema)
        if op in (
            "updateCredential",
            "updateFolder",
            "updateDataTableColumn",
            "updatePromotionEnvironment",
            "updatePromotionProvider",
        ):
            body = {"name": "renamed"}
        if op in ("updateDataTableRows", "upsertDataTableRow"):
            body.update(
                filter={
                    "filters": [{"columnName": "order", "condition": "eq", "value": 42}]
                },
                data={"done": True},
                dryRun=True,
                returnData=True,
            )
        if op in ("createWorkflow", "updateWorkflow"):
            body.update(nodes=[], settings={}, connections={})
        if op == "createPromotionProvider":
            body["auth"] = {"authType": "ssh-key"}
        if op == "createCredential":
            body.update(
                type="ollamaApi", data={"baseUrl": "https://models.example.org"}
            )
            set_field("ui", "ollamaOrigin", body["data"]["baseUrl"])
        if op == "updateSamlConfiguration":
            for k in ("metadata", "signingPrivateKey", "signingCertificate"):
                body[k] = "__n8n_BLANK_VALUE_e5362baf-c777-4d57-a609-6eaf1f9e87f6"
        if op == "setOidcConfiguration":
            body["clientSecret"] = (
                "__n8n_CLIENT_SECRET_VALUE_e5362baf-c777-4d57-a609-6eaf1f9e87f6"
            )
        if op == "updateLdapConfiguration":
            body.update(
                loginEnabled=True,
                connectionUrl="directory.example.org",
                connectionSecurity="tls",
                connectionPort=636,
                baseDn="dc=example,dc=org",
                bindingAdminDn="cn=bind,dc=example,dc=org",
                bindingAdminPassword="__n8n_BLANK_VALUE_e5362baf-c777-4d57-a609-6eaf1f9e87f6",
            )
            set_field("property", "loginEnabled", "true")
        if op in ("testOtelTrace", "updateOtelSettings"):
            body["exporterHeaders"] = ""
        if op == "createPromotionEnvironment":
            body["remote"]["remoteUrl"] = "https://example.org/team/project.git"
            for name in ("name", "scope", "providerId", "direction"):
                set_field("property", name, body[name])
            set_field("ui", "remoteUrl", body["remote"]["remoteUrl"])
            set_field("ui", "branchName", body["settings"]["branchName"])
        elif isinstance(body, list):
            set_field("body", "tagIds", body)
        elif "oneOf" in schema:
            set_field("body", "payload", body)
        else:
            for k, v in body.items():
                if op == "updateLdapConfiguration" and k in (
                    "loginEnabled",
                    "bindingAdminPassword",
                    "allowUnauthorizedCerts",
                ):
                    continue
                if op == "createCredential" and k in ("data", "type"):
                    continue
                if k in (
                    "auth",
                    "clientSecret",
                    "signingPrivateKey",
                    "signingCertificate",
                    "metadata",
                    "exporterHeaders",
                    "dryRun",
                    "returnData",
                ) or (k == "type" and "LogStreaming" in op):
                    continue
                set_field("property", k, v)
        headers["content-type"] = "application/json"
    if query:
        path += "?" + urlencode(query, quote_via=quote)
    return {
        "kind": plan["kind"],
        "config": config,
        "method": row["method"],
        "path": path,
        "headers": headers,
        "body": body,
        "status": row["status"],
        "empty": "response" not in row,
        "list": row.get("list", False),
    }


if __name__ == "__main__":
    _, plans = build()
    fixtures = [fixture(op, ROWS[op], plan) for op, plan in plans.items()]
    Path("wire.jsonl").write_text("".join(compact(f) + "\n" for f in fixtures))
