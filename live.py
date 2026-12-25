# /// script
# requires-python = ">=3.11"
# dependencies = ["playwright==1.66.1", "wasmtime==45.0.0"]
# ///
"""Exercise the compiled guest against a disposable n8n 3.7.6. No external API key."""

import http.client
import json
import secrets
import subprocess
import tempfile
import time
import tomllib
import uuid
from contextlib import ExitStack
from pathlib import Path

from playwright.sync_api import sync_playwright

import plugin_lab as lab
from cases import AUTH, BASE
from fixture_tls import NODE, certs

IMAGE = (
    "n8nio/n8n@sha256:159f0a34add1ebc16dfc788997f2c2d7efafc505527ce735564245520df7d7b4"
)

# Script only the model's response. n8n is responsible for credentials, agent
# execution, session history, and recording the two distinct executions.
MODEL = r"""
const fs = require('node:fs'), https = require('node:https');
https.createServer({key:fs.readFileSync('/fixture/key'),cert:fs.readFileSync('/fixture/cert')},
  async (req,res) => {
    let data = '';
    for await (const chunk of req) data += chunk;
    const body = JSON.parse(data || '{}');
    const history = JSON.stringify(body.messages || []);
    const content = history.includes('Order 42') && history.includes('Status?')
      ? 'Shipped' : 'Order 42';
    const message = {role:'assistant', content};
    if (req.url === '/api/chat') {
      res.setHeader('content-type','application/x-ndjson');
      res.end(JSON.stringify({model:body.model, created_at:new Date().toISOString(),
        message, done:true, done_reason:'stop', prompt_eval_count:2, eval_count:1})+'\n');
    } else if (req.url === '/v1/chat/completions') {
      const base = {id:'chatcmpl-fixture',model:body.model,created:Math.floor(Date.now()/1000)};
      if (body.stream) {
        res.setHeader('content-type','text/event-stream');
        res.end('data: '+JSON.stringify({...base,object:'chat.completion.chunk',
          choices:[{index:0,delta:message,finish_reason:'stop'}]})+'\n\ndata: [DONE]\n\n');
      } else {
        res.setHeader('content-type','application/json');
        res.end(JSON.stringify({...base,object:'chat.completion',
          choices:[{index:0,message,finish_reason:'stop'}]}));
      }
    } else {res.writeHead(404).end();}
}).listen(443);
"""


def docker(*args):
    return subprocess.check_output(["docker", *args], text=True, timeout=240).strip()


def setup(cleanup):
    network = "n8n-" + secrets.token_hex(6)
    docker("network", "create", "--internal", network)
    cleanup.callback(docker, "network", "rm", network)
    db = docker(
        "run",
        "--rm",
        "-d",
        "--network",
        network,
        "--network-alias",
        "db",
        "-e",
        "POSTGRES_HOST_AUTH_METHOD=trust",
        "-e",
        "POSTGRES_DB=n8n",
        "postgres:18-alpine",
    )
    cleanup.callback(docker, "rm", "-f", db)
    work = Path(
        cleanup.enter_context(tempfile.TemporaryDirectory(dir="target"))
    ).resolve()
    certs(work, "models.example.org")
    model = docker(
        "run",
        "--rm",
        "-d",
        "--network",
        network,
        "--network-alias",
        "models.example.org",
        "-v",
        f"{work}:/fixture:ro",
        NODE,
        "node",
        "-e",
        MODEL,
    )
    cleanup.callback(docker, "rm", "-f", model)
    instance = docker(
        "run",
        "--rm",
        "-d",
        "--network",
        network,
        "-p",
        "127.0.0.1::5678",
        "-v",
        f"{work}/ca.pem:/fixture-ca.pem:ro",
        "-e",
        "NODE_EXTRA_CA_CERTS=/fixture-ca.pem",
        "-e",
        "DB_TYPE=postgresdb",
        "-e",
        "DB_POSTGRESDB_HOST=db",
        "-e",
        "DB_POSTGRESDB_DATABASE=n8n",
        "-e",
        "DB_POSTGRESDB_USER=postgres",
        "-e",
        "N8N_OTEL_EXPORTER_OTLP_HEADERS=x-example=private-sentinel",
        "-e",
        "N8N_DIAGNOSTICS_ENABLED=false",
        "-e",
        "N8N_VERSION_NOTIFICATIONS_ENABLED=false",
        "-e",
        "N8N_SECURE_COOKIE=false",
        "-e",
        "N8N_PERSONALIZATION_ENABLED=false",
        IMAGE,
    )
    cleanup.callback(docker, "rm", "-f", instance)
    docker("network", "connect", "bridge", instance)
    port = int(docker("port", instance, "5678/tcp").rsplit(":", 1)[1])
    deadline = time.monotonic() + 90
    while True:
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=2)
        try:
            conn.request("GET", "/healthz/readiness")
            if conn.getresponse().status == 200:
                break
        except OSError:
            pass
        finally:
            conn.close()
        if time.monotonic() > deadline:
            raise RuntimeError("Disposable n8n did not become ready")
        time.sleep(0.5)
    origin = f"http://127.0.0.1:{port}"
    # Provision only this new instance via the n8n UI. Keep the token in memory.
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        page = browser.new_page()
        page.route(
            "**/*",
            lambda route: (
                route.continue_()
                if route.request.url.startswith(origin + "/")
                else route.abort()
            ),
        )
        page.goto(origin)
        page.wait_for_url(origin + "/setup")
        for field, value in {
            "email": "fixture@example.org",
            "firstName": "Test",
            "lastName": "Owner",
            "password": "A1" + secrets.token_urlsafe(27),
        }.items():
            page.locator(f"input[name={field}]").fill(value)
        page.get_by_role("button", name="Next").click()
        page.wait_for_url(lambda url: "/setup" not in url)
        page.goto(origin + "/settings/api")
        page.get_by_text("Create API key", exact=True).first.click()
        dialog = page.get_by_role("dialog")
        dialog.locator("input").first.fill("Disposable smoke test")
        with page.expect_response(
            lambda r: r.request.method == "POST" and "api-key" in r.url.lower()
        ) as response:
            dialog.get_by_text("Save", exact=True).click()
        key = response.value.json()["data"]["rawApiKey"]
        browser.close()
    return port, key


def smoke(port, key):
    class Local(lab.Host):
        def _answer(self, sent, request, maximum):
            assert sent["url"].startswith(BASE + "/")
            path = "/api/v1" + sent["url"][len(BASE) :]
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=25)
            try:
                conn.request(
                    sent["method"],
                    path,
                    sent["body"],
                    dict(sent["headers"]) | {"X-N8N-API-KEY": key},
                )
                response = conn.getresponse()
                data = response.read(maximum + 1)
                assert len(data) <= maximum and key.encode() not in data
                if path == "/api/v1/settings/otel":
                    assert (
                        b"private-sentinel" not in data
                        and b"__n8n_BLANK_VALUE_" in data
                    )
                return lab.record(status=response.status, headers=[], body=data)
            finally:
                conn.close()

    lab.Host = Local
    guest = lab.Plugin("plugin.wasm")
    rows = {r["kind"]: r for r in guest.descriptors()}
    manifest = tomllib.loads(Path("manifest.toml").read_text())

    def run(op, *, source=None, **fields):
        wire = next(row for row in samples if row["config"]["operation"] == op)
        config = {"operation": op, "resource": wire["config"]["resource"], **fields}
        case = {
            "inputs": {"main": [source or {}]},
            "config": config,
            "credential": AUTH,
        }
        host, result = lab.execute(guest, rows[wire["kind"]], case, manifest)
        assert len(host.requests) == 1 and "error" not in result, (
            op,
            result.get("error"),
        )
        print("ok", op)
        return result["output"]["main"]

    samples = list(map(json.loads, Path("wire.jsonl").read_text().splitlines()))
    assert "data" in run("getDiscover")[0]
    webhook = uuid.uuid4().hex
    nodes = [
        {
            "id": str(uuid.uuid4()),
            "name": "Trigger",
            "type": "n8n-nodes-base.webhook",
            "typeVersion": 2,
            "position": [0, 0],
            "webhookId": webhook,
            "parameters": {
                "path": webhook,
                "httpMethod": "GET",
                "responseMode": "onReceived",
            },
        },
        {
            "id": str(uuid.uuid4()),
            "name": "Fail",
            "type": "n8n-nodes-base.stopAndError",
            "typeVersion": 1,
            "position": [300, 0],
            "parameters": {"errorMessage": "fixture"},
        },
    ]
    connections = {
        "Trigger": {"main": [[{"node": "Fail", "type": "main", "index": 0}]]}
    }
    wid = run(
        "createWorkflow",
        name="Order sync",
        nodes=nodes,
        connections=connections,
        settings={},
    )[0]["id"]
    assert run("getWorkflows", filterName="Order sync")[0]["id"] == wid
    version = run("getWorkflowHistory", workflowId=wid)[0]["versionId"]
    assert (
        run("getWorkflowVersion", workflowId=wid, workflowVersionId=version)[0][
            "versionId"
        ]
        == version
    )
    run(
        "publishWorkflow",
        workflowId=wid,
        versionId=version,
        confirmPublishWorkflow=True,
    )
    for _ in range(10):
        status = run("getWorkflowPublicationStatus", workflowId=wid)[0]
        if status["status"] != "in_progress":
            break
        time.sleep(0.5)
    assert status["status"] == "published" and status["liveVersionId"] == version
    # Fire only the isolated fixture's own webhook to create an error record.
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    conn.request("GET", "/webhook/" + webhook)
    assert conn.getresponse().status == 200
    conn.close()
    for _ in range(10):
        errors = run(
            "getExecutions",
            filterWorkflowId=wid,
            status="error",
            startedAfter="2026-01-01T00:00:00Z",
        )
        if errors:
            break
        time.sleep(0.5)
    assert run("getExecution", executionId=errors[0]["id"])[0]["workflowId"] == wid
    run("unpublishWorkflow", workflowId=wid, confirmUnpublishWorkflow=True)
    tid = run(
        "createDataTable",
        name="Orders",
        columns=[
            {"name": "order", "type": "number"},
            {"name": "done", "type": "boolean"},
        ],
    )[0]["id"]
    assert len(run("listDataTableColumns", dataTableId=tid)) == 2
    preview = run(
        "upsertDataTableRow",
        dataTableId=tid,
        columnName="order",
        matchValue=42,
        data={"order": 42, "done": False},
    )
    assert [r["dryRunState"] for r in preview] == ["before", "after"]
    assert not run("listDataTableRows", dataTableId=tid)
    credential = run(
        "createCredential",
        name="Model",
        ollamaOrigin="https://models.example.org",
        confirmCreateCredential=True,
    )[0]
    assert credential["type"] == "ollamaApi" and "data" not in credential
    settings = run("getOtelSettings")[0]
    assert "enabled" in settings and "exporterHeaders" not in settings
    agent = run(
        "createAgent",
        name="Orders",
        config={
            "name": "Orders",
            "model": "ollama/fixture",
            "credential": credential["id"],
            "memory": {"enabled": True, "storage": "n8n"},
            "instructions": "Report order details.",
        },
    )[0]
    assert run("listAgentVersions", agentId=agent["id"])[0]["agentId"] == agent["id"]
    run("publishAgent", agentId=agent["id"], confirmPublishAgent=True)
    first = run("runAgent", agentId=agent["id"], message="Which order?")[0]
    assert first["status"] == "success" and first["response"] == "Order 42"
    second = run(
        "runAgent",
        agentId=agent["id"],
        message="Status?",
        sessionId="{{ $json.sessionId }}",
        source=first,
    )[0]
    assert (
        second["sessionId"] == first["sessionId"]
        and second["executionId"] != first["executionId"]
    )
    assert second["status"] == "success" and second["response"] == "Shipped"
    turns = run(
        "listAgentExecutions",
        agentId=agent["id"],
        sessionId=first["sessionId"],
        status="success",
    )
    assert {row["executionId"] for row in turns} == {
        first["executionId"],
        second["executionId"],
    }


if __name__ == "__main__":
    with ExitStack() as stack:
        smoke(*setup(stack))
