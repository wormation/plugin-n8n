"""Use the stock host's disposable Postgres fixture and its TLS loopback test worker."""

import argparse
import json
import re
import secrets
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("bundle", type=Path)
parser.add_argument("--host", type=Path, default=Path("../../wormation"))
parser.add_argument("--fixture-worker", type=Path)
parser.add_argument(
    "--ui",
    action="store_true",
    help="Exercise both inspectors with Playwright and a built Admin UI",
)
parser.add_argument(
    "--all", action="store_true", help="Also replay every request in wire.jsonl"
)
parser.add_argument(
    "--stock", action="store_true", help="Stock worker: installation and discovery only"
)
args = parser.parse_args()
root = args.host.resolve()
sys.path.insert(0, str(root / "crates/plugin-host/fixtures"))
import forms
import integration as api

if args.fixture_worker:
    api.WORKER = args.fixture_worker.resolve()
calls = []
accounts = {
    ("https://one.example.org", "/a/api/v1"): secrets.token_hex(24),
    ("https://one.example.org", "/b/n8n/api/v1"): secrets.token_hex(24),
    ("https://two.example.org", "/api/v1"): secrets.token_hex(24),
}
expected = None
choice = None


def respond(method, path, headers, raw):
    origin = headers["x-fixture-origin"]
    (prefix,) = [p for h, p in accounts if h == origin and path.startswith(p + "/")]
    assert headers["X-N8N-API-KEY"] == accounts[origin, prefix]
    assert not headers.get("Authorization")
    path = path[len(prefix) :]
    calls.append((origin, prefix, method, path))
    if choice is not None:
        target, query, reply = choice
        url = urlsplit(path)
        assert method == "GET" and not raw and url.path == target
        assert parse_qs(url.query) == query, (target, url.query, query)
        return 200, reply
    if expected is not None:
        assert method == expected["method"] and path == expected["path"], (method, path)
        assert (json.loads(raw) if raw else None) == expected["body"]
        assert all(headers.get(k) == v for k, v in expected["headers"].items())
        data = {"id": "abc"}
        if expected["list"]:
            data = {"data": [data], "count": 1, "nextCursor": None}
        return expected["status"], b"" if expected["empty"] else data
    assert method == "GET" and not raw
    url = urlsplit(path)
    if url.path == "/discover":
        return 200, {"data": {"scopes": []}}
    if url.path == "/workflows":
        params = parse_qs(url.query)
        assert params["excludePinnedData"] == ["true"] and params["limit"] == ["25"]
        second = params.get("cursor") == ["page+2"]
        return 200, {
            "data": [{"name": "Sync", "id": "w2" if second else "w1"}],
            "nextCursor": None if second else "page+2",
        }
    if url.path == "/workflows/w1/history":
        return 200, {
            "data": [{"name": "Draft", "versionId": "version1"}],
            "nextCursor": None,
        }
    if url.path == "/workflows/w1":
        return 200, {"name": "Sync", "id": "w1"}
    raise AssertionError(path)


def all_choices(call, kinds, flow, account):
    global choice
    from catalog import build

    forms, _ = build()
    count = 0
    for kind, (_, form) in forms.items():
        for field, route in form.get("lookups", {}).items():
            path = route["path"]
            parents = {key: "123" for key in re.findall(r"\{(\w+)\}", path)}
            query = {}
            for key, source in route.get("query", {}).items():
                if "field" in source:
                    parents[source["field"]] = "123"
                query[key] = [source.get("value", "123")]
            if "search" in route:
                query[route["search"]] = ["Order"]
            item = {
                path[1:]: "Order " + path[1:]
                for path in [*route["label"], route["detail"], route["value"]]
            }
            reply = [item]
            if route["items"]:
                reply = {route["items"][1:]: reply}
                if "page" in route:
                    reply["nextCursor"] = None
            choice = path.format(**parents), query, reply
            before = len(calls)
            request = {
                "kind": kinds[kind],
                "field": field,
                "flowId": flow,
                "credentialId": account,
                "parents": parents,
                "search": "Order" if "search" in route else "",
            }
            try:
                result = call("PluginService/LookupPluginChoices", **request)
            except RuntimeError as err:
                if "Lookup rate limit reached" not in str(err) or len(calls) != before:
                    raise
                # The stock tenant admits 30 manual lookups per user per minute.
                # Respect its retry interval; no other error or write is retried.
                time.sleep(61)
                result = call("PluginService/LookupPluginChoices", **request)
            assert (
                len(calls) == before + 1
                and result["choices"][0]["value"] == item[route["value"][1:]]
            ), (kind, field)
            count += 1
    choice = None
    print("Installed lookup checks:", count)


def mcp_lookup(call, token, kind, account, flow, *, revoked=False):
    args = {
        "kind": kind,
        "field": "workflowVersionId",
        "credential_id": account,
        "flow_id": flow,
        "parents": {"workflowId": "w1"},
    }
    body = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {"name": "lookup_plugin_choices", "arguments": args},
    }
    req = urllib.request.Request(
        call.url + "/mcp",
        json.dumps(body).encode(),
        {
            "Authorization": "Bearer " + token,
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
            "MCP-Protocol-Version": "2025-06-18",
        },
    )
    with urllib.request.urlopen(req, timeout=15) as result:
        text = result.read().decode()
    if not text.startswith("{"):
        text = next(
            line[5:]
            for line in text.splitlines()
            if line.startswith("data:") and ("result" in line or "error" in line)
        )
    response = json.loads(text)
    if revoked:
        assert "approval" in text and (
            "error" in response or response["result"].get("isError")
        )
        return
    return response["result"]["structuredContent"]["choices"]


def exercise(call):
    global expected
    plugin = api.install(call, args.bundle)
    (recipe,) = plugin["credentialRequests"]
    kinds = {k.split("@")[0].removeprefix("tenantpkg.n8n."): k for k in plugin["kinds"]}
    kind = kinds["n8n.api"]
    activation = {
        "package": "n8n",
        "version": plugin["version"],
        "installation": plugin["installation"],
        "approvedTypes": [recipe["id"]],
        "enabled": True,
        "acknowledgeUnsigned": True,
    }
    call("PluginService/SetPluginActivation", **activation)
    (listed,) = call("PluginService/ListPlugins")["plugins"]
    grants = [dict(o, approved=True) for o in listed["operations"]]
    glyph = listed["customIcon"]
    assert glyph["viewBox"] == "0 0 64 64"
    assert glyph["attrs"]["stroke"] == "#F04B60"
    assert [child["tag"] for child in glyph["children"]] == ["path"] + ["circle"] * 4
    types = {t["type"]: t for t in call("FlowService/ListNodeTypes")["types"]}
    assert all(types[k]["customIcon"] == glyph for k in kinds.values())
    print("Verified package icon and all", len(kinds), "node icons")
    desc = types[kind]
    schema = json.loads(desc["configSchemaJson"])
    assert [f["name"] for f in schema["fields"] if f["name"] != "credential"][:2] == [
        "resource",
        "operation",
    ]
    token = call(
        "AuthService/IssueApiToken",
        name="n8n fixture",
        scopes=["flows:read", "flows:write", "credentials:read"],
    )["token"]
    mcp = forms.describe(
        call, token, kind, resource="workflow", operation="getWorkflow"
    )
    assert "workflowId" in json.dumps(mcp["configSchema"])
    assert not calls
    print("Installed", len(kinds), "kinds; verified gRPC and MCP discovery")
    if args.stock:
        return
    flow = call("FlowService/CreateFlow", name="n8n pickers")["flow"]
    call("PluginService/SetPluginActivation", **activation, operations=grants)
    private = call(
        "CredentialService/CreateCredential",
        name="Unapproved LAN",
        type=recipe["id"],
        fields={
            "origin": "https://192.168.10.20/api/v1",
            "api_key": secrets.token_hex(24),
        },
    )["credential"]["id"]
    for selected in ("", private):
        try:
            call(
                "PluginService/LookupPluginChoices",
                kind=kind,
                flowId=flow["id"],
                credentialId=selected,
                field="workflowId",
            )
        except RuntimeError as err:
            assert "LookupPluginChoices" in str(err)
        else:
            raise AssertionError("Missing or private credential allowed")
    assert not calls
    call("PluginService/SetPluginActivation", **activation, operations=[])

    def lookup(field="workflowId", **kwargs):
        return call(
            "PluginService/LookupPluginChoices",
            kind=kind,
            flowId=flow["id"],
            credentialId=account,
            field=field,
            **kwargs,
        )

    def denied():
        before = len(calls)
        try:
            lookup()
        except RuntimeError as err:
            assert "approval" in str(err)
        else:
            raise AssertionError("lookup was not denied")
        assert len(calls) == before

    for i, ((origin, prefix), key) in enumerate(accounts.items()):
        calls.clear()
        account = call(
            "CredentialService/CreateCredential",
            name=f"n8n {i}",
            type=recipe["id"],
            fields={
                "origin": origin + prefix + ("/" if i == 0 else ""),
                "api_key": key,
            },
        )["credential"]["id"]
        job = call("CredentialService/TestCredential", id=account)
        events = call("CredentialService/WatchCredentialJob", jobId=job["jobId"])
        assert events[-1]["job"]["status"] == "succeeded"
        assert calls == [(origin, prefix, "GET", "/discover")]
        denied()
        call("PluginService/SetPluginActivation", **activation, operations=grants)
        first = lookup()
        assert first["choices"][0]["value"] == "w1"
        assert lookup(continuation=first["continuation"])["choices"][0]["value"] == "w2"
        choices = lookup("workflowVersionId", parents={"workflowId": "w1"})["choices"]
        assert choices[0]["value"] == "version1"
        if not i:
            assert mcp_lookup(call, token, kind, account, flow["id"]) == choices
            before = len(calls)
            try:
                lookup("workflowVersionId", parents={"workflowId": ".."})
            except RuntimeError as err:
                assert "LookupPluginChoices" in str(err)
            else:
                raise AssertionError("Traversal was not rejected")
            assert len(calls) == before
        call("PluginService/SetPluginActivation", **activation, operations=[])
        denied()
        if not i:
            before = len(calls)
            mcp_lookup(call, token, kind, account, flow["id"], revoked=True)
            assert len(calls) == before
        config = {
            "credential": account,
            "resource": "workflow",
            "operation": "getWorkflow",
            "workflowId": "{{ $json.id }}",
        }
        before = len(calls)
        start = flow["nodes"][0]
        flow.update(
            nodes=[
                start,
                {
                    "id": "step",
                    "type": kind,
                    "x": 300,
                    "configJson": json.dumps(config),
                },
            ],
            edges=[{"from": start["id"], "to": "step"}],
        )
        saved = call(
            "FlowService/SaveFlow", flow=flow, expectedDraftVersion=flow["draftVersion"]
        )["flow"]
        flow = call("FlowService/GetFlow", id=flow["id"])["flow"]
        assert saved["nodes"] == flow["nodes"] and len(calls) == before
        result = api.run(
            call,
            kind,
            dict(config, baseUrl="https://wrong.example.org"),
            [{"id": "w1"}],
        )
        assert json.loads(result["itemsJson"]) == [{"name": "Sync", "id": "w1"}]
        pages = api.run(
            call,
            kind,
            {
                "credential": account,
                "resource": "workflow",
                "operation": "getWorkflows",
                "pages": 2,
            },
            [{}],
        )
        assert [x["id"] for x in json.loads(pages["itemsJson"])] == ["w1", "w2"]
        assert len(calls) == before + 3 and all(
            c[:2] == (origin, prefix) for c in calls
        )
        assert key not in json.dumps([events, flow, result, pages, choices])
    print(
        "Three credential roots, TLS, test, picker grants, MCP, draft, mapping and paging passed"
    )
    if args.ui:
        from inspectors import check

        call("PluginService/SetPluginActivation", **activation, operations=grants)
        check(call.url, flow["id"], root / "admin-ui/dist", calls)
    if args.all:
        call("PluginService/SetPluginActivation", **activation, operations=grants)
        all_choices(call, kinds, flow["id"], account)
        call("PluginService/SetPluginActivation", **activation, operations=[])
        rows = Path("wire.jsonl").read_text().splitlines()
        for line in rows:
            expected = json.loads(line)
            calls.clear()
            result = api.run(
                call,
                kinds[expected["kind"]],
                dict(expected["config"], credential=account),
                [{}],
            )
            op = expected["config"]["operation"]
            want = {} if expected["empty"] else {"id": "abc"}
            if op == "deleteLogStreamingDestination":
                want = {"status": expected["status"]}
            assert len(calls) == 1 and json.loads(result["itemsJson"]) == [want], op
        print("Installed wire checks:", len(rows))
    api.check_second_version(call, args.bundle, activation, flow["id"])
    print("New fixture version retained original flow pin and isolated permissions")


with tempfile.TemporaryDirectory() as folder:
    cert, keyfile = Path(folder) / "cert.pem", Path(folder) / "key.pem"
    subprocess.run(
        [
            "openssl",
            "req",
            "-x509",
            "-nodes",
            "-newkey",
            "rsa:2048",
            "-days",
            "1",
            "-subj",
            "/CN=fixture",
            "-addext",
            "subjectAltName=IP:127.0.0.1",
            "-addext",
            "basicConstraints=CA:FALSE",
            "-out",
            cert,
            "-keyout",
            keyfile,
        ],
        check=True,
        capture_output=True,
    )
    worker = root / "target/debug/wormation-worker" if args.stock else None
    with api.tenant(respond, tls=(cert, keyfile), worker_binary=worker) as client:
        exercise(client)
