# <img src="icons/route.svg" width="36" height="36" alt=""> n8n Public API for Wormation

Select an **n8n API** connection, choose a **Resource** and **Operation**, then
pick a record or map its ID from an incoming item. The default **n8n** node
lists workflows. It makes one request per input unless you opt into more pages.

[Download v1.0.0](https://github.com/wormation/plugin-n8n/releases/tag/v1.0.0) ·
[Operation and scope matrix](OPERATIONS.md) ·
[Example node configurations](examples.json) · [Build and verification](#development)

The plugin has 221 actions across ten node types. Sixteen actions support
specific variants only. Version 1.0.0 excludes [six operations](#compatibility).
The plugin uses the Public API. It does not expose a generic
request, a webhook trigger or a way to run arbitrary workflows.

## Connect

1. In n8n, open **Settings → n8n API**, create an expiring key and grant the
   minimum scopes for your operation and any optional lookups. The key owner
   also needs access to the relevant projects. Instance settings, SSO,
   log streaming, promotions, agents and policy operations can depend on the
   installed version, license, feature flags and administrator privileges.
2. Find `wormation/plugin-n8n` in the Marketplace, or verify the release
   digest and upload `n8n-1.0.0.wormation-plugin` to a test tenant. Then
   review its requested operations, approve **n8n API** and enable the version.
   The release package is unsigned. Approve only the `choices:<field>` lookups
   you want to use. Keep existing flows pinned when installing a newer version.
3. Create an **n8n API** credential. Enter the complete **n8n API base URL**
   (for example `https://automation.example.org/team/n8n/api/v1`) and the
   **API key**. Keep the proxy prefix and version. Do not include an operation,
   query string, fragment or credentials in the URL. Use simple, unencoded
   path segments. A trailing slash is optional.
4. Choose **Test** on the credential. For this example the worker calls
   `GET /team/n8n/api/v1/discover`. It injects `X-N8N-API-KEY`. The workflow
   list and workflow picker both use `/team/n8n/api/v1/workflows`. Switching
   the credential changes all three destinations. **Credential → Test** inside
   a flow tests a different thing: a credential stored in n8n.

Credential-derived hosts use standard HTTPS. A nonstandard port additionally
needs explicit tenant host approval. A private address requires your
installation’s private network policy and a tenant allowlist entry. Do not
disable TLS verification. Rotate a key by replacing the saved secret, testing
it, checking a read with the required scopes and revoking the old key in n8n.

## Choose a node

| Integrations palette | Resources |
|---|---|
| n8n | Workflows, executions, evaluations, tags |
| n8n · Data tables | Tables, columns, rows |
| n8n · Agents and skills | Agents, skills, AI preferences |
| n8n · Projects and credentials | Projects, membership, folders, credentials, variables |
| n8n · Users and roles | Users, roles, role mappings |
| n8n · Instance | Discovery, audit, insights, community packages, source control |
| n8n · Promotions | Settings, providers, environments, project changes, reviews (beta) |
| n8n · Execution limits | Instance and project limits, policies, assignments and usage (preview) |
| n8n · Node and credential policies | Policy documents, scopes and attachments (preview) |
| n8n · Settings | SSO, LDAP, security, rate limits, OpenTelemetry, log streaming |

Use **Look up** to fetch choices explicitly. Names can repeat: compare IDs and
context before selecting. Only the scalar value is saved. Set literal parents
first, for example a workflow before its version or a table before its columns.
Check the child after changing a parent. **Next page** continues cursor lists.
Folder suggestions show the first 25; use **Folder → List** with `skip` and
`take` to go further. Workflow names and repository or branch searches use
server filters; other pickers can filter the returned page locally.

Manual IDs and expressions work without picker grants. If a parent is dynamic,
use a list action and map its output, e.g. **Variable → List** → filter by
`key` → map `{{ $json.id }}` to **Variable ID**. Variables may contain private
values, so only use this approach with data suitable for flow history. There
is no automatic variable or log destination lookup. In MCP, obtain fresh
consent before calling `lookup_plugin_choices`. Describing a node needs no
live n8n request.

## Four examples

The [examples](examples.json) are individual configurations. Select a credential
on each node, substitute your IDs and keep the named input fields available
between steps. Confirm writes yourself after inspecting their targets.

* **Investigate failed runs.** Choose **Execution → List**, select a workflow
  and set **Status → Error** and **Started after** to a timestamp with zone.
  Map `{{ $json.id }}` into **Execution → Get**. Request `execution:list`,
  `execution:read` and `workflow:list` for workflow suggestions. Run details
  are off and redaction is on by default. Revealing details needs
  `execution:reveal` and can expose sensitive data. **Retry** is separate and
  may repeat external effects.
* **Publish a reviewed version.** Use **Workflow → List versions**, choose
  exactly one record and supply its workflow and version IDs to **Publish**.
  Check `workflow:read` and `workflow:activate`. After a bounded Wait, use
  **Get publication status**. `in_progress` means triggers are starting.
  For `partial`, inspect individual triggers. For `failed`, check
  `liveVersionId` before taking action. A synchronous instance may return 404.
  Use Publish, Unpublish and Get version for new flows. Activate, Deactivate
  and Get version by legacy path call their own deprecated endpoints.
* **Sync an order.** In **Row → Upsert**, choose the table and `order`
  column. Map a numeric order ID to **Match value** and an object such as
  `{"order":42,"done":false}` to **Row data**. Inspect `dryRunState` before
  turning off **Dry run**. Use `dataTableRow:upsert`, plus `dataTable:list`
  and `dataTableColumn:read` for the two pickers. For multiple conditions,
  leave **Column name** blank and provide a JSON filter, e.g.
  `{"type":"and","filters":[{"columnName":"order","condition":"eq","value":42}]}`.
  The plugin encodes query JSON. **Clear all rows** has no preview or undo.
* **Continue a conversation.** Select a published agent and use **Agent → Run**
  with `agent:execute` and optionally `agent:list`. Leave `sessionId` empty
  to start. For the next message select the same agent and map
  `{{ $json.sessionId }}` from its previous response. Enable memory on the
  n8n agent if it needs the earlier messages. The response includes a session
  ID and an execution ID; keep the agent ID available separately. Tools needing approval
  prevent the run. Check whether a run started before retrying a timeout.

## Policy rules and project execution limits

Both features require an n8n license. The examples illustrate the request
format. Replace the sample identifiers and review the target before confirming
a write. Community Edition rejects these operations even with the right scopes.

### Node and credential policies → Rules

Enter the array directly. The plugin adds the `rules` key. This example denies
one type by name:

```json
[{"id":"rule-1","action":"deny","selector":{"kind":"name","value":"demo"}}]
```

Give each rule a nonempty string `id`. Set `selector.kind` to `name` or
`package` and `selector.value` to the corresponding nonempty type or package
name. Credential policies also support `extends`. Use `allow` or `deny` for
`action`. Only instance policies and policy documents also accept `delegate`.
Read the latest version before replacing a policy.

### Execution limits → Set project limit → Payload

Choose the project in **Project ID**. Enter one complete JSON object without
a `payload` wrapper. To set a project-specific limit of 100 runs per day:

```json
{"source":"project","periodUnit":"day","maxExecutions":100}
```

Choose `day`, `week` or `month`. Include `maxExecutions` as an integer from
1 to 2147483647 or explicit JSON `null`. To assign an existing limit policy
instead, supply only `source` and the policy's UUID:

```json
{"source":"policy","policyId":"12345678-1234-4234-8234-123456789012"}
```

## Inputs and outputs

* For workflow creates and updates supply name, nodes, connections and
  settings. Literal workflow JSON preserves expressions like `={{ $json.id }}`.
  Enable **Map workflow JSON from input** for whole-value mappings, e.g.
  `{{ $json.nodes }}`. Send only writable properties. **Republish if active**
  defaults to off. A 403 during republishing may still leave a saved draft.
* Every input can cause a write. Review the number of items first. Use a
  distinct idempotency key for each logical request where offered (1–128
  visible ASCII characters). A lost reply leaves the result uncertain.
  Automatic retry is disabled. Check n8n before replaying a write.
* Cursor lists default to 25 records and one page. Set **Maximum pages** to
  1–10. This is a hard stop, even if more records exist. Select **Keep page**
  for `nextCursor`, counts and metadata; resume with the last cursor. Use
  either offset or cursor on the first workflow page. Folders use `skip`
  plus the number returned, stopping at `count`. Repeated cursors and stalled
  folder pages fail the item. Split work before 1,024 requests per invocation.
* Default output is one item per list record. Nested arrays stay intact,
  scalar results become `{"value":…}`, empty lists yield no items and empty
  successes yield `{}`. **Raw data (full response)**, where available, returns
  one `{status,headers,body}` per request with selected response headers.
  The guest limits bodies to 2 MiB and sets a 25-second HTTP timeout. Use
  smaller pages, exclude pinned data and avoid execution details for large runs.
* Only send data appropriate for workflow history. The plugin rejects known
  sensitive fields. It cannot recognize every secret embedded in user-defined
  JSON, strings, variables or workflow definitions. Use n8n credential references.

## Compatibility

**Upgrading from v0.1.2:** v1.0.0 adds field help across the ten forms.
The same 221 operations, configuration keys, defaults and permissions apply.
Keep the previous version enabled for pinned flows. Activate v1.0.0, review
the draft upgrade, select the connection and test before publishing.

The pinned [OpenAPI document](https://n8n-openapi-dfb.pages.dev/v1/openapi.yml)
identifies API 1.1.1 and n8n 3.7.6. `extract.py` checks the SHA-256 digest,
142 paths, 227 operations and lookup projections. The guest uses a built-in
catalog; it never fetches a schema or follows a returned URL. See
[OPERATIONS.md](OPERATIONS.md) for all scopes and restrictions.

* **File transfer:** both `.n8np` imports require multipart fields alongside a
  file. The worker sends one file part. Export requires a JSON POST returning
  gzip; the worker's binary download requires a bodyless GET.
* **Sensitive responses:** Create user can return invitation links and
  per-user failures. Both log destination reads may return headers or DSNs.
  The worker has no protected n8n response binding. These three operations
  and the three package transfers are omitted.
* **LDAP:** Review **Get settings** first. Replacement keeps the stored bind
  password using the [n8n 3.7.6 placeholder](https://github.com/n8n-io/n8n/blob/5ca90b3563e78ee9bfc0aefa6e22d1d324cf3be1/packages/cli/src/modules/ldap.ee/ldap.service.ee.ts#L124-L132).
  Check the LDAP host and certificate before running. Only TLS and StartTLS
  with verified certificates are supported. Use one reviewed input. Disabling
  sign-in deletes LDAP identities and requires separate confirmation. Confirm
  that another sign-in method works before changing access.
* **OpenTelemetry:** Use a server with [n8n 3.7.6 header redaction](https://github.com/n8n-io/n8n/blob/5ca90b3563e78ee9bfc0aefa6e22d1d324cf3be1/packages/cli/src/modules/otel/otel-settings.service.ts#L79-L87).
  The plugin omits exporter headers and rejects unmasked values. Replacing
  settings **clears exporter headers**. Manage authenticated exporters in n8n.
* **Limited writes:** Create credential supports only `ollamaApi` with a
  plain HTTPS origin and no API key. Update credential accepts metadata.
  Promotion providers support generated SSH keys, with no token uploads.
  Use numeric GitLab repository IDs and unscoped npm package names for paths.
  SAML and OIDC use different preservation markers. The plugin follows the
  [3.7.6 SAML mapper](https://github.com/n8n-io/n8n/blob/5ca90b3563e78ee9bfc0aefa6e22d1d324cf3be1/packages/cli/src/public-api/v1/controllers/sso-saml.mapper.ts)
  and [OIDC constant](https://github.com/n8n-io/n8n/blob/5ca90b3563e78ee9bfc0aefa6e22d1d324cf3be1/packages/cli/src/modules/sso-oidc/constants.ts).
  Check version compatibility and an alternative login first. Log destination writes support
  syslog; delete returns status only.

For 401 check the selected key and expiry. For 403 check the scope matrix,
user role, project access and license. For 404 or 405 verify the root and
the instance version using **Discovery → Get capabilities** when available.
Refresh revisions and hashes after 409; check types and filters after 400/422.
Respect 429 retry timing. Inspect upstream state after 5xx or transport errors.
Promotions separate preview, review, apply and continuation. Pass the reviewed
revision and expected source forward; never auto-confirm a conflict.
Check the `status` field even on HTTP 200: only `promoted` or `applied`
indicate completion. On `source-changed`, `preview-changed`, `blocked` or
`missing-dependencies`, stop the flow and review a fresh preview.

## Development

Use Python 3.11+, Rust 1.99 with `wasm32-unknown-unknown`, `wasm-tools`,
`uv` and a compatible Wormation CLI. The lockfile pins SDK 0.6.0; the guest
uses protocol 0.3.0. Use a fleet supporting declared lookups (0.62+);
the tested release is 0.64.0.

```sh
python3 catalog.py
python3 check.py
cargo fmt --check
cargo clippy --locked --all-targets -- -D warnings
cargo test --locked
sh build.sh
uv run plugin_lab.py manifest
uv run plugin_lab.py test cases.py
wormation-server plugin pack --manifest manifest.toml --component plugin.wasm --output target/preview.wormation-plugin
python3 verify.py target/preview.wormation-plugin
```

`uv run extract.py --schema /path/to/openapi.yml` verifies an offline copy,
including request schemas against the frozen examples.
Without `--schema` it downloads the source and checks the same digest. Review
changes before updating the pin. `extract.py --write` refreshes the factual
catalog. `python3 catalog.py --write` refreshes the manifest and matrix.
`python3 fixtures.py` explicitly regenerates the synthetic wire examples.
Review the diff independently. Tests consume the frozen examples and additional
hand-authored cases without regenerating them.

For installed tests provide Docker with Postgres 18, OpenSSL and a checkout
with built debug server/worker and the Admin UI dependencies. `--stock`
checks installation and discovery. `--all` uses the project's isolated
loopback worker fixture and synthetic TLS responses. Run the existing
`crates/plugin-host/fixtures/mock_worker.py` in a disposable host checkout
to prepare it. The optional `--ui` test requires built `admin-ui/dist` and
Playwright Chromium. `stock.py` starts the released worker image and a local
HTTPS server on an isolated Docker network. It checks private address denial
and revocation, key injection and paging across three credential URLs. Only
the test worker trusts the temporary CA.

```sh
python3 -Bu installed.py target/preview.wormation-plugin --host ../../wormation --stock
python3 -Bu stock.py target/preview.wormation-plugin --host ../../wormation
python3 -Bu installed.py target/preview.wormation-plugin --host ../../wormation --all
uv run --with playwright python -Bu installed.py target/preview.wormation-plugin --host ../../wormation --ui
```

For the live smoke test, build `plugin.wasm` and run the following with
Docker and OpenSSL available. `live.py` creates temporary Postgres and n8n containers,
sets up a local owner and API key through the browser, and exercises the
component against that instance. It deletes the containers on exit. This
test intentionally triggers a failing workflow on the disposable instance.
A local HTTPS fixture provides scripted Ollama responses for the agent test.
No external model account is required.

```sh
uv run --python 3.13 --with playwright==1.66.1 playwright install chromium
uv run --python 3.13 live.py
```

The installed fixture checks transport, approvals and response handling.
Separate smoke tests ran the compiled component with a local test transport
against disposable n8n 3.7.6 and Postgres. They covered publishing a selected
workflow version, observing `in_progress` then `published`, finding and reading
a failed webhook execution, unpublishing, replacing tags, table upsert preview
with unchanged rows, keyless Ollama credential creation and OpenTelemetry
header redaction. An older 2.31.5 instance lacked several of these routes.

Publishing and running an agent without a model returned 422. With a keyless
Ollama credential and memory enabled, n8n published the agent and carried the
first response into the second model request. The two runs had the same
session ID and distinct execution IDs. Only the model responses were scripted.
Project and promotion provider lists and LDAP settings returned 403
on the test instance. Licensed LDAP and SSO updates and promotion flows still
need live verification. `python3 check.py --release v1.0.0` checks the exact
set of exclusions and restricted variants accepted for this version. Later
tags require full coverage unless a new scope is explicitly reviewed.
