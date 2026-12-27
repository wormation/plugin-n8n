"""Run the pinned wire examples plus independent boundary and user journey checks."""

import json
from pathlib import Path

ORIGIN = "https://example.org"
BASE = ORIGIN + "/team/n8n/api/v1"
AUTH = {
    "origin": ORIGIN,
    "header": "X-N8N-API-KEY",
    "connection": {"origin": ORIGIN, "url": BASE + "/", "fields": {}},
}
cases = []


def test(name, config, steps, want, kind="n8n.api", **kwargs):
    cases.append(
        dict(
            name=name,
            kind=kind,
            config=config,
            http=steps,
            expect=dict(requests=len(steps), **want),
            credential=kwargs.pop("credential", AUTH),
            **kwargs,
        )
    )


def failed(message, category="execution"):
    return {
        "error": {"type": category, "contains": message, "excludes": "private-sentinel"}
    }


for line in Path("wire.jsonl").read_text().splitlines():
    f = json.loads(line)
    op = f["config"]["operation"]
    step = {
        "method": f["method"],
        "url": BASE + f["path"],
        "status": f["status"],
        "expect_headers": f["headers"],
    }
    if f["body"] is not None:
        step["expect_json"] = f["body"]
    obj = {"id": "abc", "nested": [1, 2]}
    if f["list"]:
        step["json"] = {"data": [obj], "nextCursor": None, "count": 1}
    elif f["empty"]:
        obj = {}
    else:
        step["json"] = obj
    if op == "deleteLogStreamingDestination":
        obj = {"status": 200}
    if op in ("createCredential", "updateCredential", "getCredential"):
        obj = {"id": "abc"}
    test(op, f["config"], [step], {"items": [obj]}, f["kind"])

    # Exercise the documented inputs independently of the frozen sample values.
    if "rules" in f["config"]:
        rules = [
            {
                "id": "rule-1",
                "action": "deny",
                "selector": {"kind": "name", "value": "demo"},
            }
        ]
        config = dict(f["config"], rules=json.dumps(rules))
        test(
            op + " rules example",
            config,
            [dict(step, expect_json=dict(f["body"], rules=rules))],
            {"items": [obj]},
            f["kind"],
        )
        if op == "putNodeTypeInstancePolicy":
            for label, value in [
                ("malformed", "["),
                ("wrapped", json.dumps({"rules": rules})),
                (
                    "credential-only selector",
                    json.dumps(
                        [dict(rules[0], selector={"kind": "extends", "value": "demo"})]
                    ),
                ),
                (
                    "missing selector value",
                    json.dumps([dict(rules[0], selector={"kind": "name"})]),
                ),
            ]:
                test(
                    label + " rules",
                    dict(config, rules=value),
                    [],
                    failed("rules"),
                    f["kind"],
                )
        if op.endswith("ProjectPolicy"):
            delegated = [dict(rules[0], action="delegate")]
            test(
                op + " rejects delegate",
                dict(config, rules=json.dumps(delegated)),
                [],
                failed("rules"),
                f["kind"],
            )
    if op == "putProjectExecutionLimit":
        limit = {"source": "project", "periodUnit": "day", "maxExecutions": 100}
        assigned = {
            "source": "policy",
            "policyId": "12345678-1234-4234-8234-123456789012",
        }
        for label, body in [
            ("project", limit),
            ("policy", assigned),
            ("null", dict(limit, maxExecutions=None)),
        ]:
            test(
                label + " limit example",
                dict(f["config"], payload=json.dumps(body)),
                [dict(step, expect_json=body)],
                {"items": [obj]},
                f["kind"],
            )
        for label, value in [
            ("malformed", "{"),
            ("wrapped", json.dumps({"payload": limit})),
            ("mixed sources", json.dumps(dict(limit, policyId=assigned["policyId"]))),
            ("zero", json.dumps(dict(limit, maxExecutions=0))),
        ]:
            test(
                label + " limit",
                dict(f["config"], payload=value),
                [],
                failed("payload"),
                f["kind"],
            )
    if op in ("getNodeTypeInstancePolicy", "getProjectExecutionLimit"):
        test(
            op + " ignores hidden writes",
            dict(f["config"], rules="[", payload="{"),
            [step],
            {"items": [obj]},
            f["kind"],
        )

workflow = {
    "resource": "workflow",
    "operation": "getWorkflow",
    "workflowId": "{{ $json.id }}",
}
run = {
    "resource": "execution",
    "operation": "getExecutions",
    "filterWorkflowId": "Q 1",
    "status": "error",
}
tag = {"resource": "tag", "operation": "createTag", "name": "{{ $json.name }}"}
url = BASE + "/workflows/w1?excludePinnedData=true"
test(
    "base overrides ignored",
    dict(
        workflow,
        baseUrl="https://wrong.example.org",
        credential={"url": "bad"},
        name="hidden",
    ),
    [{"method": "GET", "url": url, "json": {"body": False}}],
    {"items": [{"body": False}]},
    items=[{"id": "w1"}],
)
test("no connection", workflow, [], failed("credential", "config"), credential=None)
test(
    "no origin fallback",
    workflow,
    [],
    failed("credential", "config"),
    credential={"origin": ORIGIN, "connection": {"origin": ORIGIN}},
)
test("wrong pair", dict(workflow, resource="tag"), [], failed("resource", "config"))
test(
    "bad output mode",
    dict(workflow, useRawData="false"),
    [],
    failed("useRawData", "config"),
)
test("zero items", workflow, [], {"items": []}, items=[])
test("traversal", dict(workflow, workflowId="../x"), [], failed("workflowId"))
test(
    "confirmation required",
    dict(workflow, operation="deleteWorkflow", confirmDeleteTag=True),
    [],
    failed("Confirm", "config"),
)
test(
    "lost write reply",
    tag,
    [
        {
            "method": "POST",
            "url": BASE + "/tags",
            "expect_json": {"name": "new"},
            "error": "private-sentinel",
        }
    ],
    failed("unknown"),
    items=[{"name": "new"}],
)
test(
    "failed runs",
    run,
    [
        {
            "url": BASE
            + "/executions?limit=25&includeData=false&redactExecutionData=true&status=error&workflowId=Q%201",
            "json": {"data": [{"id": "72"}]},
        }
    ],
    {"items": [{"id": "72"}]},
)
test(
    "one page by default",
    {},
    [
        {
            "url": BASE + "/workflows?limit=25&excludePinnedData=true",
            "json": {"data": [], "nextCursor": "more"},
        }
    ],
    {"items": []},
)
test(
    "one page with metadata",
    {"keepPage": True},
    [{"json": {"data": [], "nextCursor": "more"}}],
    {"items": [{"data": [], "nextCursor": "more"}]},
)
test(
    "cursor short pages",
    {"pages": 3},
    [
        {"json": {"data": [{"id": 1}], "nextCursor": "n+?="}},
        {
            "url": BASE
            + "/workflows?limit=25&excludePinnedData=true&cursor=n%2B%3F%3D",
            "json": {"data": [{"id": 2}]},
        },
    ],
    {"items": [{"id": 1}, {"id": 2}], "origins": [0, 0]},
)
test(
    "repeated cursor",
    {"pages": 2, "cursor": "same"},
    [{"json": {"data": [], "nextCursor": "same"}}],
    failed("repeated"),
)
test("request budget", {"pages": 10}, [], failed("1,024", "config"), items=[{}] * 103)
test(
    "raw safe headers",
    {"useRawData": True},
    [
        {
            "json": {"data": [1]},
            "headers": {"etag": "a", "set-cookie": "private-sentinel"},
        }
    ],
    {"items": [{"status": 200, "headers": {"etag": "a"}, "body": {"data": [1]}}]},
)
test(
    "list failure stops",
    workflow,
    [{"json": {}}, {"status": 403, "body": "private-sentinel"}],
    failed("workflow:read"),
    items=[{"id": "w1"}] * 3,
)
test(
    "collect failures",
    workflow,
    [{"status": 429, "headers": {"Retry-After": "9"}}, {"json": {"id": 1}}],
    {
        "items": [{"id": 1}],
        "origins": [1],
        "item_errors": [{"index": 0, "contains": "9s"}],
    },
    items=[{"id": "w1"}] * 2,
    continue_on_item_errors=True,
)
test(
    "batches",
    workflow,
    [
        {"url": BASE + f"/workflows/{i}?excludePinnedData=true", "json": {"id": i}}
        for i in range(20)
    ],
    {"origins": list(range(20))},
    items=[{"id": str(i)} for i in range(20)],
)
test(
    "literal workflow",
    {
        "resource": "workflow",
        "operation": "createWorkflow",
        "name": "A",
        "settings": "{}",
        "connections": "{}",
        "nodes": '[{"parameters":{"value":"={{ $json.id }}"}}]',
    },
    [
        {
            "expect_json": {
                "name": "A",
                "nodes": [{"parameters": {"value": "={{ $json.id }}"}}],
                "connections": {},
                "settings": {},
            },
            "json": {},
        }
    ],
    {"items": [{}]},
)
test(
    "dry run with typed data",
    {
        "resource": "row",
        "operation": "upsertDataTableRow",
        "dataTableId": "A123456789012345",
        "columnName": "order",
        "matchValue": "{{ $json.id }}",
        "data": "{{ $json.changes }}",
    },
    [
        {
            "expect_json": {
                "dryRun": True,
                "returnData": True,
                "filter": {
                    "type": "and",
                    "filters": [
                        {"columnName": "order", "condition": "eq", "value": 42}
                    ],
                },
                "data": {"ok": False},
            },
            "json": True,
        }
    ],
    {"items": [{"value": True}]},
    "n8n.tables",
    items=[{"id": 42, "changes": {"ok": False}}],
)
test(
    "empty row filter",
    {
        "resource": "row",
        "operation": "deleteDataTableRows",
        "dataTableId": "A123456789012345",
        "filter": '{"filters":[]}',
        "confirmDeleteDataTableRows": True,
    },
    [],
    failed("non-empty"),
    "n8n.tables",
)
test(
    "sensitive reply",
    workflow,
    [{"json": {"token": "private-sentinel"}}],
    failed("withheld"),
    items=[{"id": "x"}],
)
test(
    "domain failure",
    {"resource": "agent", "operation": "runAgent", "agentId": "a", "message": "test"},
    [{"json": {"status": "error", "error": "private-sentinel"}}],
    failed("unsuccessful"),
    "n8n.agents",
)
for op in (
    "createUser",
    "getLogStreamingDestinations",
    "getLogStreamingDestination",
    "importPackage",
    "importPackageSelection",
    "exportPackage",
):
    test("blocked " + op, {"operation": op}, [], failed("valid operation", "config"))

for status, hint in [
    (401, "API key"),
    (403, "workflow:list"),
    (404, "version"),
    (409, "conflict"),
    (422, "required"),
    (429, "Rate limit"),
    (503, "retrying"),
]:
    test(
        f"safe HTTP {status}",
        {},
        [{"status": status, "body": "private-sentinel"}],
        failed(hint),
    )
for value in ["a/b", "a%2fb", "..", "a\\b", "x\n"]:
    test(
        "unsafe path " + repr(value),
        dict(workflow, workflowId=value),
        [],
        failed("workflowId"),
    )
for url_ in [
    "https://other.example.org/api/v1",
    ORIGIN + "/../api/v1",
    ORIGIN + "/a%2fb",
    ORIGIN + "/api/v1?x=1",
    ORIGIN + "/api/v1//",
]:
    test(
        "bad base " + url_,
        {},
        [],
        failed("credential", "config"),
        credential=dict(AUTH, connection={"origin": ORIGIN, "url": url_}),
    )
test(
    "encoded ID",
    dict(workflow, workflowId="x ?#é"),
    [{"url": BASE + "/workflows/x%20%3F%23%C3%A9?excludePinnedData=true", "json": {}}],
    {"items": [{}]},
)
test("cursor conflict", {"offset": 1, "cursor": "other"}, [], failed("offset"))
test("invalid maximum", {"pages": 11}, [], failed("1–10", "config"))
test(
    "bounded pages",
    {"pages": 2, "keepPage": True},
    [{"json": {"data": [], "nextCursor": x}} for x in ("a", "b")],
    {"items": [{"data": [], "nextCursor": x} for x in ("a", "b")]},
)
folders = {
    "resource": "folder",
    "operation": "listFolders",
    "projectId": "personal",
    "pages": 2,
    "skip": 2,
}
test(
    "folder offsets",
    folders,
    [
        {
            "url": BASE + "/projects/personal/folders?skip=2&take=25",
            "json": {"data": [{"id": "f"}], "count": 4},
        },
        {
            "url": BASE + "/projects/personal/folders?take=25&skip=3",
            "json": {"data": [{"id": "g"}], "count": 4},
        },
    ],
    {"items": [{"id": "f"}, {"id": "g"}]},
    "n8n.projects",
)
test(
    "stalled folders",
    folders,
    [{"json": {"data": [], "count": 3}}],
    failed("stalled"),
    "n8n.projects",
)
test("invalid reply", {}, [{"body": "private-sentinel"}], failed("Invalid JSON"))
test(
    "bad list shape",
    {},
    [{"json": {"data": "private-sentinel"}}],
    failed("Expected a list"),
)
test(
    "safe scalar list",
    {},
    [{"json": {"data": [False, 7, {"tags": ["a"]}]}}],
    {"items": [{"value": False}, {"value": 7}, {"tags": ["a"]}]},
)
test(
    "render workflow",
    {
        "operation": "createWorkflow",
        "name": "Copy",
        "mapDefinition": True,
        "mappedSettings": "{}",
        "mappedConnections": "{}",
        "mappedNodes": "{{ $json.nodes }}",
        "nodes": "invalid",
    },
    [
        {
            "expect_json": {
                "name": "Copy",
                "nodes": [{"parameters": {"text": "={{ $json.x }}"}}],
                "connections": {},
                "settings": {},
            },
            "json": {},
        }
    ],
    {"items": [{}]},
    items=[{"nodes": [{"parameters": {"text": "={{ $json.x }}"}}]}],
)
test(
    "preserve live version",
    {"operation": "getWorkflowPublicationStatus", "workflowId": "w1"},
    [
        {
            "json": {
                "status": "partial",
                "liveVersionId": "v1",
                "errorMessage": "private-sentinel",
            }
        }
    ],
    {"items": [{"status": "partial", "liveVersionId": "v1"}]},
)
test(
    "publish selected version",
    {
        "operation": "publishWorkflow",
        "workflowId": "w1",
        "versionId": "v1",
        "confirmPublishWorkflow": True,
    },
    [
        {
            "method": "POST",
            "url": BASE + "/workflows/w1/publish",
            "expect_json": {"versionId": "v1"},
            "json": {"status": "in_progress"},
        }
    ],
    {"items": [{"status": "in_progress"}]},
)
test(
    "only one tag",
    {
        "operation": "updateWorkflowTags",
        "workflowId": "w1",
        "singleTagId": "t1",
        "confirmUpdateWorkflowTags": True,
    },
    [{"method": "PUT", "expect_json": [{"id": "t1"}], "json": [{"name": "Sample"}]}],
    {"items": [{"name": "Sample"}]},
)
test(
    "no double submission",
    dict(tag, name="A", idempotencyKey="same"),
    [],
    failed("unique", "config"),
    items=[{}, {}],
)
test(
    "malformed key",
    dict(tag, name="A", idempotencyKey="bad value"),
    [],
    failed("idempotencyKey"),
)
test(
    "separate writes",
    dict(tag, idempotencyKey="{{ $json.key }}"),
    [
        {
            "expect_headers": {"idempotency-key": key},
            "expect_json": {"name": key},
            "json": {},
        }
        for key in ["a", "b"]
    ],
    {"items": [{}, {}]},
    items=[{"name": "a", "key": "a"}, {"name": "b", "key": "b"}],
)
test(
    "no direct credential data",
    {
        "resource": "credential",
        "operation": "createCredential",
        "data": {"password": "private-sentinel"},
    },
    [],
    failed("sensitive", "config"),
    "n8n.projects",
)
test(
    "no embedded auth",
    {
        "resource": "credential",
        "operation": "createCredential",
        "name": "Demo",
        "confirmCreateCredential": True,
        "ollamaOrigin": "https://private-sentinel@host.example",
    },
    [],
    failed("HTTPS origin"),
    "n8n.projects",
)
test(
    "no provider password",
    {
        "resource": "provider",
        "operation": "createPromotionProvider",
        "auth": {"password": "private-sentinel"},
    },
    [],
    failed("sensitive", "config"),
    "n8n.promotions",
)
test(
    "credential schema",
    {
        "resource": "credential",
        "operation": "getCredentialSchema",
        "credentialTypeName": "ollamaApi",
    },
    [{"json": {"properties": {"apiKey": {"type": "string"}}}}],
    {"items": [{"properties": {"apiKey": {"type": "string"}}}]},
    "n8n.projects",
)
test(
    "hide LDAP password",
    {"resource": "ldap", "operation": "getLdapConfiguration", "useRawData": True},
    [{"json": {"loginEnabled": False, "bindingAdminPassword": "private-sentinel"}}],
    {"items": [{"loginEnabled": False}]},
    "n8n.settings",
)
test(
    "agent follow-up",
    {
        "resource": "agent",
        "operation": "runAgent",
        "agentId": "a",
        "sessionId": "{{ $json.sessionId }}",
        "message": "Continue",
    },
    [
        {
            "method": "POST",
            "url": BASE + "/agents/a/run",
            "expect_json": {"message": "Continue", "sessionId": "s1"},
            "json": {"status": "success", "sessionId": "s1"},
        }
    ],
    {"items": [{"status": "success", "sessionId": "s1"}]},
    "n8n.agents",
    items=[{"sessionId": "s1"}],
)
test(
    "preview delete query",
    {
        "resource": "row",
        "operation": "deleteDataTableRows",
        "dataTableId": "A123456789012345",
        "columnName": "order",
        "matchValue": "{{ $json.order }}",
        "confirmDeleteDataTableRows": True,
    },
    [
        {
            "method": "DELETE",
            "url": BASE
            + "/data-tables/A123456789012345/rows/delete?filter=%7B%22filters%22%3A%5B%7B%22columnName%22%3A%22order%22%2C%22condition%22%3A%22eq%22%2C%22value%22%3A0%7D%5D%2C%22type%22%3A%22and%22%7D&returnData=true&dryRun=true",
            "json": [{"dryRunState": "before"}],
        }
    ],
    {"items": [{"dryRunState": "before"}]},
    "n8n.tables",
    items=[{"order": 0}],
)

ldap = next(
    row
    for row in map(json.loads, Path("wire.jsonl").read_text().splitlines())
    if row["config"]["operation"] == "updateLdapConfiguration"
)
otel = {"resource": "openTelemetry", "operation": "getOtelSettings", "useRawData": True}
for operation, markers in [
    (
        "setOidcConfiguration",
        {
            "clientSecret": "__n8n_CLIENT_SECRET_VALUE_e5362baf-c777-4d57-a609-6eaf1f9e87f6"
        },
    ),
    (
        "updateSamlConfiguration",
        dict.fromkeys(
            ("metadata", "signingPrivateKey", "signingCertificate"),
            "__n8n_BLANK_VALUE_e5362baf-c777-4d57-a609-6eaf1f9e87f6",
        ),
    ),
]:
    example = next(
        r
        for r in map(json.loads, Path("wire.jsonl").read_text().splitlines())
        if r["config"]["operation"] == operation
    )
    test(
        operation + " preserves secrets",
        example["config"],
        [
            {
                "method": "PUT",
                "expect_json": example["body"] | markers,
                "json": markers | {"loginEnabled": False},
            }
        ],
        {"items": [{"loginEnabled": False}]},
        "n8n.settings",
    )
    for prop in markers:
        test(
            operation + " rejects " + prop,
            example["config"] | {prop: "private-sentinel"},
            [],
            failed("sensitive", "config"),
            "n8n.settings",
        )
test(
    "redacted exporter headers",
    otel,
    [
        {
            "json": {
                "enabled": False,
                "exporterHeaders": "x-example="
                + ldap["body"]["bindingAdminPassword"]
                + ",x-other=",
            }
        }
    ],
    {"items": [{"enabled": False}]},
    "n8n.settings",
)
test(
    "unmasked exporter headers rejected",
    otel,
    [{"json": {"exporterHeaders": "x-example=private-sentinel"}}],
    failed("not redacted"),
    "n8n.settings",
)
for override, message, category in [
    ({"bindingAdminPassword": "private-sentinel"}, "sensitive", "config"),
    (
        {"$expressions": {"bindingAdminPassword": "{{ $json.secret }}"}},
        "sensitive",
        "config",
    ),
    ({"allowUnauthorizedCerts": True}, "sensitive", "config"),
    ({"connectionSecurity": "none"}, "connectionSecurity", "execution"),
    ({"connectionUrl": "private-sentinel@example.org"}, "hostname", "execution"),
    ({"ldapLoginEnabled": "false"}, "confirm deletion", "execution"),
]:
    test(
        "LDAP reject " + next(iter(override)),
        ldap["config"] | override,
        [],
        failed(message, category),
        "n8n.settings",
    )
test(
    "LDAP replacement is single input",
    ldap["config"],
    [],
    failed("one reviewed", "config"),
    "n8n.settings",
    items=[{}, {}],
)
test(
    "LDAP explicit disable",
    dict(ldap["config"], ldapLoginEnabled="false", confirmDeleteLdapIdentities=True),
    [
        {
            "method": "PUT",
            "expect_json": dict(ldap["body"], loginEnabled=False),
            "json": {
                "loginEnabled": False,
                "bindingAdminPassword": ldap["body"]["bindingAdminPassword"],
            },
        }
    ],
    {"items": [{"loginEnabled": False}]},
    "n8n.settings",
)
test(
    "credentials return metadata only",
    {
        "resource": "credential",
        "operation": "createCredential",
        "name": "Ollama",
        "ollamaOrigin": "https://model.example.org",
        "confirmCreateCredential": True,
        "useRawData": True,
    },
    [
        {
            "method": "POST",
            "expect_json": {
                "name": "Ollama",
                "type": "ollamaApi",
                "data": {"baseUrl": "https://model.example.org"},
            },
            "json": {"id": "c", "data": {"apiKey": "private-sentinel"}},
        }
    ],
    {"items": [{"id": "c"}]},
    "n8n.projects",
)
env = {
    "resource": "environment",
    "operation": "createPromotionEnvironment",
    "name": "Export",
    "scope": "projects",
    "direction": "promote",
    "promotionProviderId": "p",
    "branchRepositoryId": "45",
    "remoteUrl": "git@example.org:team/project.git",
    "branchName": "orders",
    "createBranchOnPromotion": False,
}
test(
    "guided promotion",
    env,
    [
        {
            "expect_json": {
                "name": "Export",
                "scope": "projects",
                "direction": "promote",
                "providerId": "p",
                "remote": {
                    "schemaVersion": 1,
                    "remoteUrl": "git@example.org:team/project.git",
                },
                "settings": {
                    "schemaVersion": 1,
                    "baseBranchName": "orders",
                    "createBranchOnPromotion": False,
                },
            },
            "json": {"id": "created"},
        }
    ],
    {"items": [{"id": "created"}]},
    "n8n.promotions",
)
test(
    "reject token remote",
    dict(env, remoteUrl="https://private-sentinel@example.org/repo"),
    [],
    failed("embedded credentials"),
    "n8n.promotions",
)
test(
    "numeric branch path",
    {
        "resource": "provider",
        "operation": "getPromotionProviderRepositoryBranches",
        "promotionProviderId": "p",
        "repositoryId": "team",
    },
    [],
    failed("numeric repository"),
    "n8n.promotions",
)
policy = "12345678-1234-4234-8234-123456789012"
source = {"environmentId": policy, "branchName": "orders", "commitSha": "a" * 40}
apply = {
    "resource": "environment",
    "operation": "applyPackage",
    "promotionEnvironmentId": policy,
    "confirmApplyPackage": True,
    "expectedSource": "{{ $json.git }}",
    "expectedPreviewRevision": "{{ $json.revision }}",
}
for status in ("blocked", "source-changed", "preview-changed", "applied"):
    receipt = {"status": status, "environmentId": policy, "git": source}
    test(
        "apply result " + status,
        apply,
        [
            {
                "method": "POST",
                "url": BASE + "/promotions/environments/" + policy + "/apply",
                "expect_json": {
                    "expectedSource": source,
                    "expectedPreviewRevision": "b" * 64,
                },
                "json": receipt,
            }
        ],
        {"items": [receipt]},
        "n8n.promotions",
        items=[{"git": source, "revision": "b" * 64}],
    )
test(
    "refuse malformed preview revision",
    apply,
    [],
    failed("expectedPreviewRevision"),
    "n8n.promotions",
    items=[{"git": source, "revision": "bad"}],
)
test(
    "preserve inaccessible dependency count",
    {"operation": "getWorkflowDependencies", "workflowId": "w1", "keepPage": True},
    [{"json": {"data": [], "inaccessibleCount": 2, "nextCursor": None}}],
    {"items": [{"data": [], "inaccessibleCount": 2, "nextCursor": None}]},
)
test(
    "separate role lists",
    {"resource": "role", "operation": "getAllRoles"},
    [
        {
            "json": {
                "global": [{"slug": "global:member"}],
                "project": [{"slug": "project:editor"}],
            }
        }
    ],
    {
        "items": [
            {
                "global": [{"slug": "global:member"}],
                "project": [{"slug": "project:editor"}],
            }
        ]
    },
    "n8n.access",
)
test(
    "insert row IDs",
    {
        "resource": "row",
        "operation": "createDataTableRows",
        "dataTableId": "A123456789012345",
        "rows": '[{"value":0},{"value":1}]',
        "returnType": "id",
        "confirmCreateDataTableRows": True,
    },
    [
        {
            "expect_json": {"data": [{"value": 0}, {"value": 1}], "returnType": "id"},
            "json": [{"id": 80}, {"id": 81}],
        }
    ],
    {"items": [{"id": 80}, {"id": 81}]},
    "n8n.tables",
)
test(
    "assign one",
    {
        "resource": "limitPolicy",
        "operation": "assignExecutionLimitPolicyProjects",
        "policyId": policy,
        "singleProjectId": "project",
        "confirmAssignExecutionLimitPolicyProjects": True,
    },
    [{"method": "POST", "expect_json": {"projectIds": ["project"]}, "status": 204}],
    {"items": [{}]},
    "n8n.limits",
)
test(
    "unassign one",
    {
        "resource": "limitPolicy",
        "operation": "unassignExecutionLimitPolicyProjects",
        "policyId": policy,
        "assignedProjectId": "project",
        "confirmUnassignExecutionLimitPolicyProjects": True,
    },
    [
        {
            "method": "DELETE",
            "url": BASE
            + "/execution-limits/policies/"
            + policy
            + "/projects?projectIds=project",
            "status": 204,
        }
    ],
    {"items": [{}]},
    "n8n.limits",
)
test(
    "root list",
    {"operation": "getWorkflowTags", "workflowId": "w1"},
    [{"json": [{"name": "Sync"}, {"name": "Sync", "id": "other"}]}],
    {"items": [{"name": "Sync"}, {"name": "Sync", "id": "other"}]},
)
test(
    "cancel accepted",
    {
        "resource": "evaluation",
        "operation": "cancelTestRun",
        "workflowId": "w",
        "runId": "r",
        "confirmCancelTestRun": True,
    },
    [{"status": 202, "json": {"id": "r", "status": "cancelled"}}],
    {"items": [{"id": "r", "status": "cancelled"}]},
)
test("oversized read", {}, [{"body": "a" * (2 * 1024 * 1024 + 1)}], failed("2 MiB"))
test(
    "rate limit timing",
    {},
    [{"status": 429, "headers": {"Retry-After": "120"}, "body": "private-sentinel"}],
    failed("120s"),
)
test(
    "failed publish keeps previous version",
    {"operation": "getWorkflowPublicationStatus", "workflowId": "w1"},
    [
        {
            "json": {
                "status": "failed",
                "liveVersionId": "previous",
                "errorMessage": "private-sentinel",
            }
        }
    ],
    {"items": [{"status": "failed", "liveVersionId": "previous"}]},
)
