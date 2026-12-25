# /// script
# requires-python = ">=3.11"
# dependencies = ["wasmtime==45.0.0"]
# ///
"""Run a compiled Wormation plugin against scripted HTTP replies.

  uv run plugin_lab.py new DIR --language rust --id acme-shop --kind acme.orders --host api.acme.com
  uv run plugin_lab.py inspect  [--component plugin.wasm]
  uv run plugin_lab.py manifest [--write]
  uv run plugin_lab.py test cases.json [--only NAME]

The component runs unchanged with the limits of a Wormation 0.62.0 host: request
budgets, batch windows, approved hosts, body sizes, fuel, output and origins.
Nothing touches the network. Expressions support $json paths and $itemIndex; give other
values per item in "rendered". Case format: references/testing.md
"""
import argparse
import json
import re
import runpy
import shutil
import sys
import tomllib
import uuid
from pathlib import Path
from urllib.parse import urlsplit

import wasmtime
from wasmtime import component as wc

MIB = 1024 * 1024
FUEL = 1_000_000_000
WINDOW = 15
BLOCKED_HEADERS = {"host", "proxy-authorization", "connection", "upgrade", "content-length", "transfer-encoding"}
FORGES = {"githubApi": "github-api", "gitlabApi": "gitlab-api", "forgejoApi": "forgejo-api"}
UPLOADS = {"form-data": "binary-upload-form-data", "raw": "binary-upload-raw"}


class Problem(Exception):
    """The host would reject this component, manifest or output."""


class Unsupported(Exception):
    """The lab cannot simulate this; it says nothing about the plugin."""


def need(ok, message):
    if not ok:
        raise Problem(message)


def record(**fields):
    value = wc.Record()
    for name, item in fields.items():
        setattr(value, name.replace("_", "-"), item)
    return value


def reply(ok, value):
    return wc.Variant("ok" if ok else "err", value)


# --- component -----------------------------------------------------------


class Plugin:
    def __init__(self, path):
        config = wasmtime.Config()
        config.consume_fuel = True
        config.wasm_component_model = True
        self.engine = wasmtime.Engine(config)
        try:
            self.component = wc.Component.from_file(self.engine, str(path))
        except wasmtime.WasmtimeError as error:
            raise Problem(f"{path} is not a component: {str(error).splitlines()[0]}") from None
        exports = self.component.type.exports(self.engine)
        found = [v for v in ("0.2.0", "0.3.0") if f"wormation:node/node@{v}" in exports]
        need(found, "the component exports no wormation:node/node@0.2.0 or @0.3.0")
        self.version = found[0]
        self.v3 = self.version == "0.3.0"
        self.host = None

    def start(self, fuel):
        linker = wc.Linker(self.engine)
        linker.allow_shadowing = True
        linker.add_wasip2()
        with linker.root() as root:
            with root.add_instance(f"wormation:node/host@{self.version}") as host:
                names = ["log", "http-fetch"]
                if self.v3:
                    names += ["now-ms", "render", "download", "upload", "notify-approval"]
                for name in names:
                    host.add_func(name, self._import(name))
        store = wasmtime.Store(self.engine)
        store.set_wasi(wasmtime.WasiConfig())
        store.set_limits(memory_size=128 * MIB)
        store.set_fuel(fuel)
        try:
            return store, linker.instantiate(store, self.component)
        except wasmtime.WasmtimeError as error:
            raise Problem(f"the component does not start: {str(error).splitlines()[-1]}") from None

    def _import(self, name):
        def call(_store, *args):
            return getattr(self.host or Metadata(), name.replace("-", "_"))(*args)
        return call

    def call(self, store, instance, name, *args):
        node = instance.get_export_index(store, f"wormation:node/node@{self.version}")
        func = instance.get_func(store, instance.get_export_index(store, name, node))
        try:
            result = func(store, *args)
            if hasattr(func, "post_return"):
                func.post_return(store)
            return result
        except wasmtime.WasmtimeError as error:
            text = str(error)
            if store.get_fuel() < 10_000 or "all fuel consumed" in text:
                raise Problem(f"{name} ran out of fuel" + (
                    "; build descriptors and output ports with less work or fewer kinds per component"
                    if name != "execute" else "; process less data per execution, see references/testing.md")) from None
            raise Problem(f"{name} trapped: {text.strip()[-600:]}") from None

    def descriptors(self):
        store, instance = self.start(10_000_000)
        rows = [vars(row) for row in self.call(store, instance, "descriptors")]
        need(rows, "the component exports no kinds")
        for row in rows:
            try:
                row["schema"] = json.loads(row["config-schema"])
            except json.JSONDecodeError as error:
                raise Problem(f"{row['kind']}: config-schema is not JSON: {error}") from None
            need(isinstance(row["schema"], dict), f"{row['kind']}: config-schema must be an object")
        return rows


class Metadata:
    """Imports while the host reads descriptors or output ports."""

    def log(self, *_):
        return None

    def http_fetch(self, *_):
        return "HTTP is available only during node execution"

    def now_ms(self):
        return "unavailable during metadata inspection"

    def _denied(self, *_):
        return reply(False, "unavailable during metadata inspection")

    render = download = notify_approval = _denied

    def upload(self, *_):
        return "unavailable during metadata inspection"


def requirements(row):
    """Derive a 0.3.0 kind's manifest `requires` as the host does."""
    kind, schema, retry = row["kind"], row["schema"], row["automatic-retry"]
    fields = schema.get("fields") or []
    need(len(set(row["requires"])) == len(row["requires"]), f"{kind}: duplicate capability")
    out = set(row["requires"])

    def check(ok, message):
        need(ok, f"{kind}: {message}")

    transfers = out & {"binary-upload", "binary-download"}
    check("batch" not in out or row["inputs"] == ["main"], "batch requires a single main input")
    check("batch" not in out or not transfers, "binary transfers cannot use batch")
    check("binary-upload" not in out or not retry, "binary-upload requires automatic retry off")
    check("approval" not in out or (not retry and out <= {"approval", "expressions", "clock"}),
          "approval requires an isolated kind without automatic retry")
    if "uploadFormats" in schema:
        formats = schema["uploadFormats"]
        check(isinstance(formats, list) and formats and "binary-upload" in out and set(formats) <= set(UPLOADS)
              and len(set(formats)) == len(formats), "uploadFormats needs binary-upload and unique form-data or raw")
        out |= {UPLOADS[name] for name in formats}
    if schema.get("requiredHttpCredential") is True:
        check("http" in out, "requiredHttpCredential needs http")
        out.add("required-http-credential")
    if "forgeCredential" in schema:
        check("required-http-credential" in out and schema["forgeCredential"] in FORGES,
              "forgeCredential needs requiredHttpCredential and a known type")
        out.add(FORGES[schema["forgeCredential"]])
    for field in fields:
        if "lookup" in field:
            check("http" in out and field.get("type") == "string", f"lookup on {field.get('name')} needs http and a string field")
            parent = field.get("lookupParent")
            check((parent is None) == (field["lookup"] in ("repositories", "projects")),
                  f"lookup on {field.get('name')}: only labels, labelIds and branches need lookupParent")
            out.add(":".join(["lookup", field["lookup"], field["name"], *([parent] if parent else [])]))
    if "lookups" in schema:
        check("http" in out and "protectedHttp" not in schema and isinstance(schema["lookups"], dict),
              "lookups need HTTP and a map of string fields")
        profiles = sum("lookup" in field for field in fields)
        check(profiles + len(schema["lookups"]) <= 16, "at most 16 lookups per kind")
        for name, route in schema["lookups"].items():
            targets = [f for f in fields if f.get("name") == name]
            check(len(targets) == 1 and targets[0].get("type") == "string"
                  and "lookup" not in targets[0] and "lookupParent" not in targets[0],
                  f"invalid lookup target: {name}")
            check(isinstance(route, dict), f"lookups.{name} needs a declaration object")
            out.add(f"choices:{name}")
    if any("dependsOn" in field for field in fields):
        out.add("dependent-choices")
    if schema.get("signedResponse") is True:
        check(not retry and row["inputs"] == ["main"] and {"http", "expressions"} <= out <= {"http", "expressions", "clock"},
              "signedResponse needs http and expressions, no batch and no automatic retry")
        out.add("signed-response")
    if "callbackTrigger" in schema:
        check(not retry and not row["dynamic-outputs"] and not row["inputs"] and row["outputs"] == ["main"] and not out,
              "a callback trigger needs no inputs, one main output, no capabilities and no automatic retry")
        out.add("callback-trigger")
    if schema.get("httpAlternative") is True:
        check("http" in out and not transfers, "httpAlternative needs ordinary http")
        out.add("http-alternative")
    if schema.get("downloadEnvelope") is True:
        check("binary-download" in out, "downloadEnvelope needs binary-download")
        out.add("download-envelope")
    batched_http = {"batch", "http"} <= out
    if "httpBodyMiB" in schema:
        check(schema["httpBodyMiB"] == 10 and batched_http, "httpBodyMiB must be 10 and needs batch and http")
        out.add("http-body-10m")
    if schema.get("pagedReads") is True:
        check(batched_http, "pagedReads needs batch and http")
        out.add("paged-reads")
    if "pageLimit" in schema:
        check(schema["pageLimit"] == 100 and "paged-reads" in out, "pageLimit must be 100 and needs pagedReads")
        out.add("extended-pages")
    if schema.get("randomHex") is True:
        check({"batch", "expressions"} <= out, "randomHex needs batch and expressions")
        out.add("random-hex")
    if "protectedHttp" in schema:
        raise Unsupported(f"{kind}: protectedHttp requirements depend on the action; see references/requirements.md")
    return sorted(out)


def advice(plugin, rows, manifest):
    """Likely mistakes that the host accepts."""
    for row in rows:
        for field in row["schema"].get("fields") or []:
            where = f"{row['kind']}: field {field.get('name')}"
            if field.get("name") == "credential":
                yield f"{where}: remove it, the host adds the picker"
            if field.get("expression") is True and not plugin.v3:
                yield f"{where}: the default protocol cannot render per-item expressions; the guest receives the raw template"
            if field.get("expression") is True and plugin.v3 and "expressions" not in row["requires"]:
                yield f"{where}: add the expressions capability to render it"
        if plugin.v3 and "http" in row["requires"] and "batch" not in row["requires"]:
            yield f"{row['kind']}: without batch, one execution may send only 16 requests"
        if plugin.v3 and "http" in row["requires"] and not any(
                manifest.get(k) for k in ("hosts", "tenant_hosts", "hosts_from_credentials", "http_credential")):
            yield f"{row['kind']}: uses http, but the manifest has no destination"


# --- manifest ------------------------------------------------------------


def policies(plugin, rows):
    if not plugin.v3:
        for row in rows:
            need("lookups" not in row["schema"], f"{row['kind']}: declared lookups need protocol 0.3.0")
        return {}
    return {row["kind"]: {"automatic_retry": row["automatic-retry"], "requires": requirements(row)} for row in rows}


def manifest_problems(plugin, rows, manifest):
    kinds = [row["kind"] for row in rows]
    if sorted(manifest.get("kinds", [])) != sorted(kinds):
        yield f"kinds must be {json.dumps(kinds)}"
    if manifest.get("protocol") != ("0.3.0" if plugin.v3 else None):
        yield 'protocol must be "0.3.0"' if plugin.v3 else "the component uses the default protocol; remove protocol"
    wanted, actual = policies(plugin, rows), manifest.get("execution", {})
    for kind in sorted(set(wanted) | set(actual)):
        want, have = wanted.get(kind), actual.get(kind)
        if want is None:
            yield f'remove [execution."{kind}"]'
        elif have is None:
            yield f'add [execution."{kind}"]'
        else:
            if have.get("automatic_retry") != want["automatic_retry"]:
                yield f"{kind}: automatic_retry must be {json.dumps(want['automatic_retry'])}, as in the descriptor"
            requires = set(have.get("requires", []))
            if missing := set(want["requires"]) - requires:
                yield f"{kind}: add {', '.join(sorted(missing))} to requires"
            if extra := requires - set(want["requires"]):
                yield f"{kind}: remove {', '.join(sorted(extra))} from requires"


def write_manifest(path, plugin, rows):
    """Replace kinds, protocol and execution. Everything else stays as it is."""
    text = re.sub(r'(?ms)^\[execution\b.*?(?=^\[|\Z)', "", path.read_text())
    text = re.sub(r"(?m)^protocol\s*=.*\n", "", text)
    kinds = "kinds = " + json.dumps([row["kind"] for row in rows])
    if plugin.v3:
        kinds += '\nprotocol = "0.3.0"'
    text, count = re.subn(r"(?ms)^kinds\s*=\s*\[.*?\]", lambda _: kinds, text, count=1)
    if not count:
        text = kinds + "\n" + text
    for kind, policy in policies(plugin, rows).items():
        text = text.rstrip() + (f'\n\n[execution."{kind}"]\nautomatic_retry = {json.dumps(policy["automatic_retry"])}'
                                f'\nrequires = {json.dumps(policy["requires"])}\n')
    tomllib.loads(text)
    path.write_text(text)


# --- execution -----------------------------------------------------------


def evaluate(expression, item, index):
    if expression == "$itemIndex":
        return index
    if not re.fullmatch(r'\$json(\.[A-Za-z_$][\w$]*|\[\d+\]|\["[^"\]]*"\])*', expression):
        raise Unsupported(f'expression {{{{ {expression} }}}} is neither a $json path nor $itemIndex; set "rendered" in the case')
    value = item
    for name, position, key in re.findall(r'\.([A-Za-z_$][\w$]*)|\[(\d+)\]|\["([^"\]]*)"\]', expression[5:]):
        if position:
            value = value[int(position)] if isinstance(value, list) and int(position) < len(value) else None
        else:
            value = value.get(name or key) if isinstance(value, dict) else None
    return value


def render_template(value, item, index):
    if isinstance(value, list):
        return [render_template(entry, item, index) for entry in value]
    if isinstance(value, dict):
        return {key: render_template(entry, item, index) for key, entry in value.items()}
    if not isinstance(value, str) or "{{" not in value:
        return value
    if whole := re.fullmatch(r"\s*\{\{((?:(?!\}\}).)*)\}\}\s*", value, re.S):
        return evaluate(whole[1].strip(), item, index)

    def text(match):
        found = evaluate(match[1].strip(), item, index)
        return "" if found is None else found if isinstance(found, str) else json.dumps(found, separators=(",", ":"))
    return re.sub(r"\{\{(.*?)\}\}", text, value, flags=re.S)


class Host:
    """The imports of one execution."""

    def __init__(self, case, row, manifest, requires, v3):
        self.case, self.row, self.manifest = case, row, manifest
        self.requires, self.v3 = requires, v3
        self.items = case["inputs"]
        self.config = case.get("config", {})
        self.script = [dict(step) for step in case.get("http", []) for _ in range(step.get("repeat", 1))]
        self.credential = case.get("credential")
        self.requests, self.logs, self.mismatches = [], [], []
        self.limit, self.window, self.read_only, self.window_start = 16, None, None, 0
        self.random_used, self.unsupported, self.fuel = set(), None, 0

    # Exceptions inside imports become traps, so remember the reason first.
    def _stop(self, message):
        self.unsupported = self.unsupported or message
        raise Unsupported(message)

    def log(self, level, message):
        self.logs.append(f"{level}: {message}")

    def now_ms(self):
        return self.case.get("now_ms", 1767225600000) if "clock" in self.requires else "missing clock capability"

    def render(self, name, origin):
        try:
            return reply(True, json.dumps(self._render(name, origin)))
        except Problem as error:
            return reply(False, str(error))
        except Unsupported as error:
            self._stop(str(error))

    def _render(self, name, origin):
        need("expressions" in self.requires, "missing expressions capability")
        need(self.window is None or (origin.port == "main" and origin.index in self.window), "render outside current batch")
        if name == "$randomHex" and "random-hex" in self.requires:
            need(self.window is not None and origin.index not in self.random_used, "random value unavailable for this input")
            self.random_used.add(origin.index)
            return uuid.uuid4().hex + uuid.uuid4().hex
        field = next((f for f in self.row["schema"].get("fields", []) if f.get("name") == name and
                      f.get("expression") is True and f.get("runtimeExpression") is not False), None)
        need(field and name != "credential", "not a declared expression field")
        need(origin.port in self.items, "unknown input")
        need(origin.index < len(self.items[origin.port]), "unknown input item")
        if name in self.case.get("rendered", {}):
            return self.case["rendered"][name][origin.index]
        value = self.config.get(name)
        if name not in self.config or (value is None and field.get("jsonTemplate")):
            need("default" in field, "missing field")
            value = field["default"]
        elif field.get("jsonTemplate") and field.get("type") == "code" and isinstance(value, str) and not value.lstrip().startswith("{{"):
            try:
                value = json.loads(value)
            except json.JSONDecodeError:
                raise Problem("invalid JSON template") from None
        return render_template(value, self.items[origin.port][origin.index], origin.index)

    def http_fetch(self, request):
        try:
            return self._fetch(request)
        except Problem as error:
            return str(error)

    def _fetch(self, request):
        if self.v3:
            need("http" in self.requires, "missing http capability")
            if self.window is not None and "paged-reads" in self.requires:
                read = request.method == "GET" and request.body is None
                self.read_only = read if self.read_only is None else self.read_only
                need(read == self.read_only, "cannot mix paged reads and other requests")
                each = (100 if "extended-pages" in self.requires else 10) if read else 1
                self.limit = min(self.window_start + each * len(self.window), 1024)
        need(len(self.requests) < self.limit, "plugin HTTP request limit reached")
        body = None if request.body is None else bytes(request.body)
        sent = {"method": request.method, "url": request.url, "headers": [list(h) for h in request.headers],
                "body": None if body is None else body.decode("utf-8", "replace")}
        self.requests.append(sent)
        url = urlsplit(request.url)
        allowed = {host.removeprefix("https://") for host in self.manifest.get("hosts", [])}
        if self.credential:
            allowed.add(urlsplit(self.credential.get("origin", "")).netloc)
        need(url.scheme == "https" and url.netloc in allowed - {""} and "@" not in url.netloc, "plugin HTTP target is not allowed")
        maximum = (10 if "http-body-10m" in self.requires else 2) * MIB
        need(len(sent["headers"]) <= 64 and len(body or b"") <= maximum, "plugin HTTP request exceeds its size limit")
        for name, _ in sent["headers"]:
            low = name.lower()
            need(re.fullmatch(r"[!#$%&'*+.^_`|~0-9a-z-]+", low), "invalid plugin HTTP header")
            need(low not in BLOCKED_HEADERS, "plugin HTTP header is not allowed")
            need(not self.credential or low not in ("authorization", self.credential.get("header", "").lower()),
                 "plugin cannot override an authentication header")
        if self.v3 and request.__dict__["timeout-ms"] == 0:
            raise Problem("plugin HTTP deadline exceeded")
        return self._answer(sent, request, maximum)

    def _answer(self, sent, request, maximum):
        if not self.script:
            self.mismatches.append(f"unexpected request {len(self.requests)}: {sent['method']} {sent['url']}")
            return "no scripted reply"
        step = self.script.pop(0)
        self._compare(step, sent)
        if "error" in step:
            return step["error"]
        body = json.dumps(step["json"]) if "json" in step else step.get("body", "")
        data = body.encode()
        limit = min(request.__dict__["max-response-bytes"], maximum) if self.v3 else 2 * MIB
        if limit == 0:
            return record(status=step.get("status", 200), headers=[], body=b"")
        need(len(data) <= limit, "plugin HTTP response exceeds requested limit" if limit != 2 * MIB else "plugin HTTP response exceeds 2 MiB")
        headers = step.get("headers", {"content-type": "application/json"} if "json" in step else {})
        return record(status=step.get("status", 200), headers=[(k.lower(), str(v)) for k, v in headers.items()], body=data)

    def _compare(self, step, sent):
        number = len(self.requests)
        for key in ("method", "url"):
            if key in step and step[key] != sent[key]:
                self.mismatches.append(f"request {number}: {key} is {sent[key]!r}, expected {step[key]!r}")
        headers = {name.lower(): value for name, value in sent["headers"]}
        for name, value in step.get("expect_headers", {}).items():
            if headers.get(name.lower()) != value:
                self.mismatches.append(f"request {number}: header {name} is {headers.get(name.lower())!r}, expected {value!r}")
        if "expect_json" in step:
            try:
                actual = json.loads(sent["body"] or "")
            except json.JSONDecodeError:
                actual = sent["body"]
            if actual != step["expect_json"]:
                self.mismatches.append(f"request {number}: body is {json.dumps(actual)}, expected {json.dumps(step['expect_json'])}")

    def download(self, *_):
        self._stop("file transfers and approvals need a development link (Wormation 0.61+) or an installed package")

    upload = notify_approval = download


def error(kind, message, index=None):
    return {"error": {"type": kind, "message": message[:2048], "index": index}}


def invalid_choice(schema, config):
    """The host checks dependent selects before it starts the guest."""
    fields = {field.get("name"): field for field in schema.get("fields") or []}
    for name, field in fields.items():
        if not (key := field.get("dependsOn")):
            continue
        parent, bound = fields[key], config.get("$expressions", {})
        chosen, value = config.get(key, parent.get("default")), config.get(name, field.get("default"))

        def offered(select, wanted):
            return [o for o in select.get("options", []) if o["value"] == wanted and not o.get("disabled")]
        if key in bound or name in bound or not offered(parent, chosen) or \
                not any(chosen in o.get("parents", []) for o in offered(field, value)):
            return f"choose a valid {name} for {key}"
    return None


def execute(plugin, row, case, manifest):
    v3 = plugin.v3
    requires = set(requirements(row)) if v3 else set()
    inputs = case["inputs"]
    host = Host(case, row, manifest, requires, v3)
    if "required-http-credential" in requires and not host.credential:
        return host, error("config", "HTTP credential required")
    if "dependent-choices" in requires and (message := invalid_choice(row["schema"], host.config)):
        return host, error("config", message)
    config = {k: v for k, v in host.config.items() if k != "credential"}
    if host.credential and "connection" in host.credential:
        config["credential"] = host.credential["connection"]
    config = json.dumps(config)
    batch = "batch" in requires
    main = inputs.get("main", [])
    if batch and (len(main) > 1024 or set(inputs) - {"main"}):
        return host, error("config", "batch requires at most 1024 items on the main input only; split larger batches")
    plugin.host = None
    store, instance = plugin.start(10_000_000)
    ports = plugin.call(store, instance, "output-ports", row["kind"], config) if row["dynamic-outputs"] else row["outputs"]
    need(len(set(ports)) == len(ports) <= 64 and all(re.fullmatch(r"[A-Za-z0-9_-]{1,64}", p) for p in ports), f"invalid output ports {ports}")
    store.set_fuel(FUEL)
    plugin.host = host
    rows = []
    for offset in range(0, max(len(main), 1) if batch else 1, WINDOW):
        window = range(offset, min(offset + WINDOW, len(main)))
        if batch:
            host.window, host.window_start = window, len(host.requests)
            host.limit = host.window_start + (0 if "paged-reads" in requires else len(window) + (offset == 0))
        ctx = {"node_id": "lab", "run_id": "lab", "config": config, "resumed": False,
               "inputs": [record(port=port, items=json.dumps(items[offset:window.stop] if batch else items)) for port, items in inputs.items()]}
        if v3:
            ctx |= {"batch": record(offset=offset, total=len(main)) if batch else None,
                    "collect_item_errors": case.get("continue_on_item_errors", False)}
        else:
            ctx |= {"run_input": "{}"}
        try:
            result = plugin.call(store, instance, "execute", row["kind"], record(**ctx))
            host.fuel = 1 - store.get_fuel() / FUEL
        except Problem:
            if host.unsupported:
                raise Unsupported(host.unsupported) from None
            raise
        if isinstance(result, wc.Variant):
            return host, error(result.tag, result.payload)
        if isinstance(result, str):
            need(not batch, "batch cannot suspend")
            return host, {"suspend": result}
        if not v3:
            return host, collect_default(ports, result)
        if failed := check_window(result, ports, inputs, window if batch else None, case):
            return host, failed
        rows += result
    return host, collect_v3(ports, rows)


def parse_item(text, port):
    try:
        value = json.loads(text)
    except json.JSONDecodeError:
        value = None
    need(isinstance(value, dict), f"every item on {port} must be a JSON object, got {text[:120]}")
    return value


def collect_default(ports, result):
    output = {}
    for entry in result:
        need(entry.port in ports and entry.port not in output, f"unexpected or repeated output port {entry.port}")
        items = json.loads(entry.items)
        need(isinstance(items, list) and all(isinstance(i, dict) for i in items), f"port {entry.port} must be a JSON array of objects")
        output[entry.port] = items
    return {"output": output, "origins": {}, "item_errors": []}


def check_window(rows, ports, inputs, window, case):
    for row in rows:
        origin = row.payload.origin
        need(origin or not window, "batch output requires an origin")
        if origin:
            need(origin.port in inputs and origin.index < len(inputs[origin.port]), f"unknown origin {origin.port}[{origin.index}]")
            need(window is None or origin.index in window, f"origin {origin.index} is outside the current batch window; add batch.offset")
        if row.tag == "item":
            need(row.payload.port in ports, f"unknown output port {row.payload.port}")
            parse_item(row.payload.item, row.payload.port)
        elif not case.get("continue_on_item_errors", False):
            return error("execution", row.payload.message, origin.index)
    return None


def collect_v3(ports, rows):
    output, origins, errors = ({"main": []} if list(ports) == ["main"] else {}), {}, []
    for row in rows:
        value, origin = row.payload, row.payload.origin
        if row.tag == "failure":
            errors.append({"index": origin.index, "message": value.message[:2048]})
            continue
        output.setdefault(value.port, []).append(json.loads(value.item))
        origins.setdefault(value.port, []).append(origin.index if origin else None)
    for port, found in origins.items():
        need(None not in found or set(found) == {None}, f"inconsistent output lineage on {port}: set origins on all items or none")
    size = sum(len(row.payload.item) for row in rows if row.tag == "item")
    need(size <= 32 * MIB, "output limit exceeded")
    return {"output": output, "origins": origins, "item_errors": errors}


# --- cases ---------------------------------------------------------------


def compare(case, host, result):
    expect = case.get("expect", {})
    unknown = set(expect) - {"items", "output", "origins", "item_errors", "error", "requests", "suspend"}
    if unknown:
        yield f"unknown expectations {sorted(unknown)}"
    yield from host.mismatches
    if host.script:
        yield f"{len(host.script)} scripted replies were not requested, next: {host.script[0].get('method', '')} {host.script[0].get('url', '')}"
    if "requests" in expect and len(host.requests) != expect["requests"]:
        yield f"sent {len(host.requests)} requests, expected {expect['requests']}"
    failure = result.get("error")
    if "error" in expect:
        want = expect["error"]
        if not failure:
            yield f"succeeded, expected an error {want}"
            return
        if want.get("type", failure["type"]) != failure["type"]:
            yield f"{failure['type']} error, expected {want['type']}: {failure['message']}"
        yield from text_checks("error", want, failure["message"])
        return
    if failure:
        yield f"{failure['type']} error: {failure['message']}"
        return
    if "suspend" in result or "suspend" in expect:
        if result.get("suspend") != expect.get("suspend"):
            yield f"suspended until {result.get('suspend')}, expected {expect.get('suspend')}"
        return
    wanted = expect.get("output", {"main": expect["items"]} if "items" in expect else None)
    if wanted is not None and wanted != result["output"]:
        yield f"output is {json.dumps(result['output'])[:1500]}\n      expected {json.dumps(wanted)[:1500]}"
    if "origins" in expect and result["origins"].get("main", []) != expect["origins"]:
        yield f"origins are {result['origins'].get('main', [])}, expected {expect['origins']}"
    errors = expect.get("item_errors", [])
    if [e["index"] for e in result["item_errors"]] != [e["index"] for e in errors]:
        yield f"item errors are {result['item_errors']}, expected {errors}"
    else:
        for want, have in zip(errors, result["item_errors"]):
            yield from text_checks(f"item error {want['index']}", want, have["message"])


def text_checks(label, want, message):
    if want.get("contains", "") not in message:
        yield f"{label} does not contain {want['contains']!r}: {message}"
    if want.get("excludes") and want["excludes"] in message:
        yield f"{label} must not contain {want['excludes']!r}: {message}"


def load_cases(path):
    data = runpy.run_path(str(path))["cases"] if path.suffix == ".py" else json.loads(path.read_text())
    cases = data["cases"] if isinstance(data, dict) else data
    for number, case in enumerate(cases, 1):
        case.setdefault("name", f"case {number}")
        case.setdefault("inputs", {"main": case.get("items", [{}])})
    return cases


def run_cases(plugin, rows, manifest, cases):
    kinds = {row["kind"]: row for row in rows}
    failed = skipped = 0
    for case in cases:
        kind = case.get("kind", rows[0]["kind"] if len(rows) == 1 else None)
        host = None
        try:
            need(kind in kinds, f'set "kind" to one of {sorted(kinds)}')
            host, result = execute(plugin, kinds[kind], case, manifest)
            problems = list(compare(case, host, result))
        except Problem as problem:
            problems = [str(problem)]
        except Unsupported as reason:
            print(f"SKIP {case['name']}: {reason}")
            skipped += 1
            continue
        host = host or plugin.host
        usage = f" ({len(host.requests)} requests, {host.fuel:.0%} fuel)" if host and not problems else ""
        print(("FAIL " if problems else "ok   ") + case["name"] + usage)
        for problem in problems:
            print(f"    - {problem}")
        if problems and host:
            for number, sent in enumerate(host.requests[:5], 1):
                print(f"      request {number}: {sent['method']} {sent['url']} {(sent['body'] or '')[:300]}")
            for line in host.logs[-10:]:
                print(f"      log {line}")
        failed += bool(problems)
        plugin.host = None
    print(f"{len(cases) - failed - skipped} passed, {failed} failed, {skipped} skipped")
    return 1 if failed or skipped else 0


def create(args):
    """Copy a starter that already builds and passes its cases."""
    starters = Path(__file__).resolve().parent.parent / "assets" / "starters"
    need(starters.is_dir(), "run `new` from the installed skill; a project copy has no starters")
    need(not args.dir.exists() or not any(args.dir.iterdir()), f"{args.dir} is not empty")
    need(re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", args.id), "--id must be lowercase words joined by hyphens")
    need(re.fullmatch(r"[a-z0-9-]+\.[a-z0-9.-]+", args.kind), "--kind must be namespaced, such as acme.orders")
    need(re.fullmatch(r"[a-z0-9.-]+(:\d+)?", args.host), "--host must be a host name without https://")
    title = args.name or args.kind.replace(".", " ").replace("-", " ").title()
    for source in ("shared", args.language):
        shutil.copytree(starters / source, args.dir, dirs_exist_ok=True)
    (args.dir / "gitignore").rename(args.dir / ".gitignore")
    for path in args.dir.rglob("*"):
        if path.is_file():
            text = path.read_text()
            for old, new in (("api.acme.example", args.host), ("acme-records", args.id),
                             ("acme.records", args.kind), ("Acme Records", title)):
                text = text.replace(old, new)
            path.write_text(text)
    shutil.copy(__file__, args.dir / "plugin_lab.py")
    print(f"Created {args.dir}. Next: cd {args.dir} && sh build.sh && python3 check.py")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    new = commands.add_parser("new")
    new.add_argument("dir", type=Path)
    new.add_argument("--language", choices=("rust", "javascript", "python"), default="rust")
    new.add_argument("--id", required=True, help="package ID, such as acme-shop")
    new.add_argument("--kind", required=True, help="node kind, such as acme.orders")
    new.add_argument("--host", required=True, help="API host, such as api.acme.com")
    new.add_argument("--name", help="node name in the editor")
    for name in ("inspect", "manifest", "test"):
        sub = commands.add_parser(name)
        sub.add_argument("--component", type=Path, default=Path("plugin.wasm"))
        sub.add_argument("--manifest", type=Path, default=Path("manifest.toml"))
        if name == "manifest":
            sub.add_argument("--write", action="store_true", help="update kinds, protocol and execution")
        if name == "test":
            sub.add_argument("cases", type=Path, help="JSON file, or a Python file that sets `cases`")
            sub.add_argument("--only", help="run the case with this name")
    args = parser.parse_args()
    if args.command == "new":
        return create(args)
    plugin = Plugin(args.component)
    rows = plugin.descriptors()
    manifest = tomllib.loads(args.manifest.read_text()) if args.manifest.exists() else {}
    if args.command == "inspect":
        found = policies(plugin, rows)
        print(json.dumps([{"kind": r["kind"], "protocol": plugin.version, "inputs": r["inputs"], "outputs": r["outputs"],
                           **found.get(r["kind"], {}), "schema": r["schema"]} for r in rows], indent=2))
        return 0
    if args.command == "manifest" and args.write:
        write_manifest(args.manifest, plugin, rows)
        manifest = tomllib.loads(args.manifest.read_text())
    problems = list(manifest_problems(plugin, rows, manifest))
    for problem in problems:
        print(f"MANIFEST {problem}")
    for line in advice(plugin, rows, manifest):
        print(f"ADVICE {line}")
    if problems:
        print("Run `manifest --write` to fix the manifest.")
        return 1
    if args.command == "manifest":
        print("Manifest matches the component.")
        return 0
    cases = load_cases(args.cases)
    if args.only:
        cases = [case for case in cases if case["name"] == args.only]
    if not cases:
        print("No cases to run.")
        return 1
    return run_cases(plugin, rows, manifest, cases)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (Problem, Unsupported, OSError, ValueError) as problem:
        sys.exit(f"error: {problem}")
