"""Compile the reviewed catalog into immutable descriptors and per-action request plans."""

import argparse
import json
import re
import tomllib
from collections import defaultdict
from pathlib import Path

ROWS = {
    k: v
    for line in Path("operations.jsonl").read_text().splitlines()
    for k, v in json.loads(line).items()
}
GROUPS = {
    "api": ("n8n", "Workflow Executions Evaluation Tags"),
    "tables": ("Data tables", "DataTable"),
    "agents": ("Agents and skills", "Agent Skill AiPreference"),
    "projects": ("Projects and credentials", "Projects Folders Credential Variables"),
    "access": ("Users and roles", "User Role RoleMappingRule"),
    "instance": ("Instance", "Discover Audit Insights CommunityPackage SourceControl"),
    "promotions": ("Promotions", "Promotions"),
    "limits": ("Execution limits", "ExecutionLimits"),
    "policies": ("Node and credential policies", "NodeTypePolicy CredentialTypePolicy"),
    "settings": (
        "Settings",
        "SettingsRateLimits SecurityPolicy SettingsLdap SettingsSsoSaml SettingsSsoOidc SettingsOtel LogStreaming",
    ),
}
BLOCKED = {
    "importPackage": "File upload cannot send required conflictPolicy alongside the file.",
    "importPackageSelection": "File upload cannot send required selection fields alongside the file.",
    "exportPackage": "Binary downloads require GET; n8n returns gzip from POST.",
    "createUser": "Invitation links can grant access; response also carries per-user failures.",
    "getLogStreamingDestinations": "Webhook headers and DSNs may be present.",
    "getLogStreamingDestination": "Webhook headers and DSNs may be present.",
}
RESTRICTED = {
    "getOtelSettings": "Requires n8n 3.7.6 server-side redaction. Exporter headers are omitted.",
    "updateLdapConfiguration": "Preserve the stored bind password. Use a trusted LDAP host with TLS or StartTLS and certificate verification.",
    "createCredential": "Ollama without authentication only. Configure keys directly in n8n.",
    "updateCredential": "Metadata only; change secrets and type in n8n.",
    "updateSamlConfiguration": "Keep existing signing material and metadata.",
    "setOidcConfiguration": "Keep existing client secret.",
    "createPromotionProvider": "n8n-generated SSH key only.",
    "updatePromotionProvider": "Rename or configure; no token or key exchange.",
    "createLogStreamingDestination": "Syslog only.",
    "updateLogStreamingDestination": "Syslog only.",
    "deleteLogStreamingDestination": "Status receipt only.",
    "testOtelTrace": "No exporter headers.",
    "updateOtelSettings": "No exporter headers. Replaces existing headers with an empty value.",
    "updatePackage": "Unscoped npm package names only.",
    "uninstallPackage": "Unscoped npm package names only.",
    "getPromotionProviderRepositoryBranches": "Use a numeric repository ID.",
}
RISK = (
    "delete",
    "remove",
    "clear",
    "archive",
    "stop",
    "retry",
    "install",
    "uninstall",
    "updatePackage",
    "transfer",
    "publish",
    "unpublish",
    "activate",
    "deactivate",
    "change",
    "push",
    "pull",
    "apply",
    "continue",
    "promote",
    "disconnect",
    "replace",
    "unassign",
    "cancel",
    "updateWorkflowTags",
    "updateExecutionTags",
    "runLdapSync",
    "updateCredential",
    "createCredential",
    "createDataTableRows",
    "updateDataTableRows",
    "addUsersToProject",
    "addProjectToPromotionEnvironment",
    "updatePromotion",
    "connectPromotion",
    "createTestRun",
)
IMPACT = {
    "stopManyExecutions": "Without a workflow or date filter this can stop every run in the selected states.",
    "clearDataTableRows": "Deletes every row in the selected table. There is no filter, preview or undo.",
    "deleteDataTableRows": "With Dry run off, deletes all matching rows. Preview first.",
    "updateDataTableRows": "With Dry run off, updates every matching row for each input.",
    "publishWorkflow": "Starts the selected version’s triggers. Check publication status to see which version is live.",
    "retryExecution": "Replays a previous execution. External effects can happen again.",
    "installPackage": "Installs third-party code on the n8n instance. Check its source and version.",
    "updateWorkflowTags": "Replaces all workflow tags. An empty array removes every tag.",
    "updateExecutionTags": "Replaces annotation tags. These IDs are separate from workflow tags.",
    "deleteWorkflow": "Review dependencies before deleting this workflow and its history.",
    "deleteDataTable": "Review dependencies first. All rows and columns will be deleted.",
    "deleteProject": "Check the project’s workflows and credentials before deleting it.",
}
RESOURCES = {
    "Executions": "execution",
    "Projects": "project",
    "Folders": "folder",
    "Tags": "tag",
    "Variables": "variable",
    "Discover": "discovery",
    "RoleMappingRule": "roleMapping",
    "SettingsRateLimits": "rateLimits",
    "SettingsSsoSaml": "saml",
    "SettingsSsoOidc": "oidc",
    "SettingsLdap": "ldap",
    "SettingsOtel": "openTelemetry",
}
LABELS = {
    "getInstanceExecutionLimit": "Get instance limit",
    "putInstanceExecutionLimit": "Replace instance limit",
    "getProjectExecutionLimit": "Get project limit",
    "putProjectExecutionLimit": "Set project limit",
    "deleteProjectExecutionLimit": "Remove project limit",
    "getExecutionLimitScopePolicy": "Get assigned policy",
    "putExecutionLimitScopePolicy": "Set policy",
    "addUsersToProject": "Add members",
    "changeUserRoleInProject": "Change member role",
    "deleteUserFromProject": "Remove member",
    "getPromotionProviderRepositories": "List repositories",
    "getPromotionProviderRepositoryBranches": "List branches",
    "getPromotionEnvironmentMissingProjects": "List missing projects",
    "getPromoteCheck": "Check before promoting",
    "getInstanceApplyChanges": "Preview changes",
    "getInstanceApplyChangeDetails": "Review change details",
    "continueApplyPackage": "Continue after review",
    "getOtelSettings": "Get settings (without headers)",
    "updateOtelSettings": "Replace settings and clear headers",
    "testOtelTrace": "Send a test trace",
    "getLdapSync": "Get sync status",
    "getLdapConfiguration": "Get settings",
    "updateLdapConfiguration": "Replace settings (keep bind password)",
    "getRoleMappingRules": "List rules",
    "getInstalledPackages": "List installed packages",
    "getLogStreamingEventTypes": "List event types",
    "createLogStreamingDestination": "Create syslog destination",
    "updateLogStreamingDestination": "Update syslog destination",
    "getPromotionEnvironments": "List",
    "getPromotionProviders": "List",
    "getPromotionReviews": "List",
    "getPromotionReview": "Get",
    "listAiPreferences": "List",
    "getTestRuns": "List test runs",
    "getTestCases": "List test cases",
    "createCredential": "Create Ollama credential (no key)",
    "updateCredential": "Update metadata",
    "listAgents": "List",
    "listAgentVersions": "List versions",
    "getAgentVersion": "Get version",
    "listSkills": "List",
    "listDataTables": "List",
    "listDataTableColumns": "List",
    "createDataTableColumn": "Create",
    "updateDataTableColumn": "Update",
    "deleteDataTableColumn": "Delete",
    "deleteDataTableRows": "Delete matching rows",
    "updateDataTableRows": "Update matching rows",
    "getWorkflowDependencies": "List dependencies",
    "getDataTableDependencies": "List dependencies",
    "getCredentialDependencies": "List dependencies",
    "getProjectUsers": "List",
    "listFolders": "List",
    "getWorkflowHistory": "List versions",
    "getWorkflowVersion": "Get version",
    "getDeprecatedWorkflowVersion": "Get version by legacy path",
    "getWorkflowPublicationStatus": "Get publication status",
    "getDiscover": "Get capabilities",
    "getExecutions": "List",
    "getWorkflows": "List",
    "getUsers": "List",
    "getCredentials": "List",
    "getTags": "List",
    "getAllRoles": "List",
    "getProjects": "List",
    "getVariables": "List",
    "listDataTableRows": "List",
    "upsertDataTableRow": "Upsert",
    "createDataTableRows": "Insert rows",
    "clearDataTableRows": "Clear all rows permanently",
    "stopManyExecutions": "Stop multiple runs",
    "runAgent": "Run",
    "getExecutionTags": "Get annotation tags",
    "updateExecutionTags": "Replace annotation tags",
    "updateWorkflowTags": "Replace tags",
    "getWorkflowTags": "Get tags",
    "setOidcConfiguration": "Replace settings (keep client secret)",
    "updateSamlConfiguration": "Replace settings (keep signing material)",
}
HELP = {
    "ollamaOrigin": "HTTPS origin for the new Ollama credential, e.g. https://models.example.org. No key, path or URL parameters.",
    "versionId": "Choose a reviewed version or leave blank for the current draft when publishing.",
    "rows": 'Array of row objects, e.g. [{"order":42,"done":false}].',
    "data": "Map an object such as {{ $json.changes }} or enter JSON.",
    "columns": 'Example: [{"name":"order","type":"number"},{"name":"done","type":"boolean"}].',
    "returnData": "Include affected records and before/after states for previews.",
    "status": "Filter executions by their status.",
    "branchName": "Choose a repository above for suggestions, or enter the branch directly.",
    "limit": "Records per page, 1–250.",
    "cursor": "Use nextCursor from a previous page.",
    "publishIfActive": "Off saves a draft. On may replace the live version even when triggers are still starting.",
    "sessionId": "Reuse a session ID to continue the conversation.",
    "workflowVersionId": "Choose a version from this workflow’s history.",
    "message": "Runs the published agent. Approval-dependent tools are unsupported.",
    "idempotencyKey": "Unique per logical request. Map a distinct key for each input item.",
    "columnName": "Select a column to build one condition, or leave empty to use a JSON filter.",
    "dryRun": "Preview changes without modifying the table. Turn off to apply.",
    "includeData": "Include run details. Large executions may exceed the response limit.",
    "redactExecutionData": "Revealing data requires execution:reveal. Keep secrets out of workflow history.",
    "projectId": "Choose a project or map its ID.",
    "credentialId": "An n8n credential ID, separate from the API connection.",
    "workflowId": "Choose a workflow by name or map its ID.",
    "userId": "Choose a user or enter an ID. Get also accepts an email address.",
    "filter": "Use JSON. For rows, provide a non-empty filters array.",
    "skip": "Number of folders to skip.",
    "take": "Folders per page.",
    "startedAfter": "Start timestamp, including time zone.",
    "startedBefore": "End timestamp, including time zone.",
    "expectedPreviewRevision": "Use the revision from the reviewed preview.",
    "connectionUrl": "LDAP host only, e.g. directory.example.org. Check the trusted destination before keeping the bind password.",
    "connectionPort": "LDAP port, usually 636 for TLS or 389 for StartTLS.",
    "tagIds": 'Array of tag references, e.g. [{"id":"abc"}]. An empty array removes all tags.',
}
# Key these by node and final field name. Changing a description inside add()
# can split a shared field and change the configuration key in saved flows.
RULES_EXAMPLE = (
    '[{"id":"rule-1","action":"deny","selector":{"kind":"name","value":"demo"}}]'
)
LIMIT_EXAMPLE = '{"source":"project","periodUnit":"day","maxExecutions":100}'
POLICY_EXAMPLE = '{"source":"policy","policyId":"12345678-1234-4234-8234-123456789012"}'
SOURCE_HELP = (
    "Copy the reviewed preview’s source object: environmentId, branchName and "
    "commitSha (40 or 64 lowercase hex characters)."
)
REFERENCE_HELP = 'Up to 500 files, e.g. [{"path":"guide.md","content":"Steps"}]. For binary files add "isBinary":true.'
AGENT_HELP = "Use an agent configuration object. Set model and credential to the model name and n8n credential ID. Keep secrets in n8n."
FIELD_HELP = {
    "policies": {
        "rules": (
            f"Enter a JSON array, e.g. {RULES_EXAMPLE}. The plugin adds the rules key. "
            "Use nonempty strings for id and selector.value. Set selector.kind to name "
            "or package (credentials also accept extends). Set action to allow or deny. "
            "Instance policies and policy documents also accept delegate; direct project "
            "policies do not. Requires an n8n license."
        ),
        "attachments": 'Replace the attachment list, e.g. [{"policyId":"demo","priority":1,"isFloor":false}]. Use a policy ID, integer priority and boolean floor flag.',
        "version": "Read the current version before writing. After a conflict, review the latest changes first.",
        "scopeId": "Enter the ID of the scope whose policy attachments you want to manage.",
    },
    "limits": {
        "payload": (
            "Enter one JSON object. Set Project ID separately. "
            f"For a project limit: {LIMIT_EXAMPLE}. Use day, week or month and "
            "an integer from 1 to 2147483647 or null. "
            f"To use an existing policy: {POLICY_EXAMPLE}. Replace policyId with its UUID. "
            "Keep the two sets of keys separate. Requires an n8n license."
        ),
        "projectIds": 'Enter 1–100 project IDs as a JSON array, e.g. ["a","b"], or choose one project above.',
        "projectIdsUnassignExecutionLimitPolicyProjects": "Enter comma-separated project IDs or choose one assigned project above.",
        "maxExecutions": "Maximum runs per period. Enter a whole number from 1 to 2147483647.",
        "maxExecutionsUpdateExecutionLimitPolicy": "Enter a whole number from 1 to 2147483647 or leave blank to keep the current limit.",
    },
    "api": {
        "statusStopManyExecutions": 'Choose one or more states from queued, running and waiting, e.g. ["queued","waiting"].',
        "mapDefinition": "Map whole workflow properties from input. Leave off to preserve embedded n8n expressions.",
        "loadWorkflow": "Use the latest saved workflow when retrying the execution.",
        "ignoreDataSizeLimit": "The plugin’s 2 MiB response limit still applies.",
    },
    "tables": {
        "filter": 'Use a JSON object. For rows, supply a condition such as {"type":"and","filters":[{"columnName":"order","condition":"eq","value":42}]} or use the column fields.',
        "index": "Position of the column in the table, starting at zero.",
    },
    "agents": {
        "config": AGENT_HELP,
        "configUpdateAgent": AGENT_HELP,
        "tools": "Supply the tools object from an n8n agent definition. Use credential references only.",
        "references": REFERENCE_HELP,
        "referencesUpdateSkill": REFERENCE_HELP,
        "baseConfigHash": "Use the configuration hash of the agent version you started editing.",
        "skillHash": "Copy the hash of the skill you reviewed before updating it.",
        "configHash": "Copy the configuration hash of the reviewed agent version.",
    },
    "projects": {
        "relations": 'List users and project roles, e.g. [{"userId":"demo","role":"project:editor"}].',
        "select": 'JSON array of folder fields to return, e.g. ["id","name"].',
        "filter": 'JSON object of folder criteria, e.g. {"name":"Orders"}.',
        "icon": 'Use type emoji or icon and its value, e.g. {"type":"emoji","value":"📦"}. Color is optional.',
        "customTelemetryTags": 'JSON array of string pairs, e.g. [{"key":"team","value":"orders"}].',
        "value": "Variable values can appear in flow history. Store secrets in credentials.",
    },
    "access": {
        "scopes": 'JSON array of permission names, e.g. ["workflow:read"].',
        "projectIds": 'JSON array of project IDs for the role mapping, e.g. ["demo"].',
        "reassignRoleSlug": "Role slug to assign to users of the role being removed.",
    },
    "instance": {
        "fileNames": 'Select at least one source control item by ID and type, e.g. [{"id":"demo","type":"workflow"}].',
        "additionalOptions": 'Choose audit categories and an inactivity threshold, e.g. {"categories":["nodes"],"daysAbandonedWorkflow":30}.',
    },
    "promotions": {
        "expectedSource": SOURCE_HELP,
        "expectedSourceContinueApplyPackage": SOURCE_HELP,
        "expectedSourceContinueApplyProjectSelection": SOURCE_HELP,
        "keys": "Enter a JSON array of 1–50 change keys from the preview.",
        "config": 'Provider settings, e.g. {"schemaVersion":1,"baseUrl":"https://git.example.org"}. Omit tokens.',
        "remote": 'Git remote, e.g. {"schemaVersion":1,"remoteUrl":"git@git.example.org:team/flows.git"}.',
        "settings": 'Use {"schemaVersion":1,"branchName":"main"} or {"schemaVersion":1,"baseBranchName":"main","createBranchOnPromotion":true}.',
        "workflowIds": 'JSON array of workflow IDs to promote, e.g. ["demo"].',
        "folderIds": 'JSON array of folder IDs to promote, e.g. ["demo"].',
        "credentialIds": 'JSON array of n8n credential IDs, e.g. ["demo"]. Keep credential values out of the flow.',
        "commitSha": "Copy the full commit hash from the reviewed source.",
    },
    "settings": {
        "redactionEnforcement": 'Minimum redaction for executions, e.g. {"floor":"production"}. Choose off, production or all.',
        "authenticationContextClassReference": "JSON array of authentication context strings from your OIDC provider.",
        "mapping": "Map email, firstName, lastName, userPrincipalName, emailVerified and n8nInstanceRole to SAML attribute names. Supply n8nProjectRoles as an array of names.",
        "signatureConfig": 'Set the XML signature prefix and location, e.g. {"prefix":"ds","location":{"reference":"/*","action":"append"}}. Actions: before, after, prepend, append.',
        "subscribedEvents": "JSON array of event names to send to this log destination.",
        "circuitBreaker": 'Use nonnegative integers for the failure threshold and window, e.g. {"maxFailures":5,"failureWindow":60}.',
        "tracesSampleRate": "Fraction of traces to sample, from 0 to 1.",
        "ignoreSSL": "Disables certificate verification for the n8n identity provider. Leave off for trusted connections.",
    },
}
DEFAULTS = {
    "returnData": True,
    "limit": 25,
    "take": 25,
    "publishIfActive": False,
    "dryRun": True,
    "excludePinnedData": True,
    "includeData": False,
    "redactExecutionData": True,
}
LITERAL = {
    "nodes",
    "connections",
    "settings",
    "nodeGroups",
    "staticData",
    "pinData",
    "shared",
}


def compact(value):
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False)


def words(name):
    text = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", name).replace("_", " ").capitalize()
    for old, new in (
        ("id", "ID"),
        ("ai", "AI"),
        ("url", "URL"),
        ("ldap", "LDAP"),
        ("saml", "SAML"),
        ("oidc", "OIDC"),
        ("mcp", "MCP"),
        ("json", "JSON"),
    ):
        text = re.sub(rf"\b{old}\b", new, text, flags=re.IGNORECASE)
    return text


def resource(row):
    tag, path = row["tag"], row["path"]
    if tag == "DataTable" and ("/columns" in path or "/rows" in path):
        return "column" if "/columns" in path else "row"
    if tag == "Projects" and "/users" in path:
        return "projectMember"
    if tag in ("ExecutionLimits", "Promotions"):
        if path.startswith("/promotions/projects"):
            return "projectPromotion"
        return {
            "policies": "limitPolicy",
            "instance": "instanceLimit",
            "projects": "projectLimit",
            "scopes": "scopeLimit",
            "providers": "provider",
            "environments": "environment",
            "settings": "promotionSettings",
            "reviews": "review",
        }[path.split("/")[2]]
    return RESOURCES.get(tag, tag[:1].lower() + tag[1:])


def title(op, row):
    tag = row["tag"]
    name = op.removesuffix(tag.rstrip("s"))
    if tag in ("NodeTypePolicy", "CredentialTypePolicy"):
        name = op.replace(tag.removesuffix("Policy"), "").replace("put", "replace")
    if tag == "ExecutionLimits" and resource(row) == "limitPolicy":
        name = op.replace("ExecutionLimitPolicy", "").replace(
            "ExecutionLimitPolicies", ""
        )
    label = LABELS.get(op, words(name))
    if row.get("deprecated"):
        label += " (deprecated)"
    elif tag in ("CredentialTypePolicy", "NodeTypePolicy", "ExecutionLimits"):
        label += " (preview)"
    elif tag in ("Promotions", "N8nPackage"):
        label += " (beta)"
    return label


def lookup(
    path,
    label="name",
    value="id",
    detail="id",
    *,
    items="/data",
    search=None,
    fixed=None,
    parent=None,
    cursor=True,
):
    route = {
        "path": path,
        "items": items,
        "label": ["/" + k for k in label.split()],
        "value": "/" + value,
        "detail": "/" + detail,
    }
    query = {k: {"value": v} for k, v in (fixed or {}).items()}
    if parent:
        query[parent] = {"field": parent, "optional": True}
    if cursor:
        query["limit"] = {"value": "25"}
        route["page"] = {"cursor": "cursor", "next": "/nextCursor"}
    if query:
        route["query"] = query
    if search:
        route["search"] = search
    return route


def lookups(group):
    project = lookup("/projects")
    user = lookup("/users", "email")
    role = lookup(
        "/roles", "displayName", "slug", "slug", items="/global", cursor=False
    )
    folders = lookup(
        "/projects/{projectId}/folders", fixed={"take": "25"}, cursor=False
    )
    columns = "/data-tables/{dataTableId}/columns"
    version = lookup(
        "/workflows/{workflowId}/history", "name createdAt", "versionId", "versionId"
    )
    provider = lookup("/promotions/providers")
    repositories = "/promotions/providers/{promotionProviderId}/repositories"
    routes = {
        "projectId": project,
        "targetProjectId": project,
        "destinationProjectId": project,
        "userId": user,
        "transferId": user,
        "memberId": lookup("/projects/{projectId}/users", "email"),
        "roleSlug": role,
        "reassignRoleSlug": role,
        "newRoleName": role,
        "projectRole": dict(role, items="/project"),
        "roleMappingRuleId": lookup("/role-mapping-rules", "role"),
        "folderId": folders,
        "parentFolderId": folders,
        "transferToFolderId": folders,
        "workflowId": lookup(
            "/workflows",
            fixed={"excludePinnedData": "true"},
            search="name",
            parent="projectId",
        ),
        "workflowVersionId": version,
        "versionId": version,
        "executionId": lookup(
            "/executions",
            "id",
            detail="status",
            fixed={"includeData": "false", "redactExecutionData": "true"},
            parent="workflowId",
        ),
        "runId": lookup(
            "/workflows/{workflowId}/test-runs", "runAt id", detail="status"
        ),
        "tagId": lookup("/tags"),
        "singleTagId": lookup("/tags"),
        "tagName": lookup("/tags", value="name"),
        "credentialId": lookup("/credentials", detail="type"),
        "credentialTypeName": lookup("/credentials", "type", "type", "name"),
        "dataTableId": lookup("/data-tables", detail="projectId"),
        "columnId": lookup(columns, items="", detail="type", cursor=False),
        "columnName": lookup(
            columns, items="", value="name", detail="type", cursor=False
        ),
        "agentId": lookup("/agents"),
        "skillId": lookup("/skills"),
        "aiPreferenceId": lookup("/ai-preferences", "scope"),
        "promotionProviderId": provider,
        "providerId": provider,
        "repositoryId": lookup(repositories, "fullPath name", search="search"),
        "remoteUrl": lookup(
            repositories, "fullPath name", "remoteUrl", search="search"
        ),
        "branchName": lookup(
            repositories + "/{repositoryId}/branches",
            "name",
            "name",
            "name",
            search="search",
        ),
        "missingProjectId": lookup(
            "/promotions/environments/{promotionEnvironmentId}/missing-projects",
            cursor=False,
        ),
        "promotionEnvironmentId": lookup(
            "/promotions/environments", detail="direction"
        ),
        "promotionReviewId": lookup("/promotions/reviews", "title id", detail="state"),
        "packageName": lookup(
            "/community-packages",
            "packageName",
            "packageName",
            "installedVersion",
            items="",
            cursor=False,
        ),
        "policyId": lookup("/execution-limits/policies"),
        "assignedProjectId": lookup("/execution-limits/policies/{policyId}/projects"),
        "singleProjectId": project,
        "nodePolicyId": lookup("/node-type-policies/policies", "kind"),
        "credentialPolicyId": lookup("/credential-type-policies/policies", "kind"),
    }
    if group == "agents":
        routes.update(
            versionId=lookup(
                "/agents/{agentId}/versions", "name createdAt", "versionId", "versionId"
            ),
            executionId=lookup(
                "/agents/{agentId}/executions", "executionId", "executionId", "status"
            ),
        )
    return routes


def field_key(row, location, name):
    if (
        name == "projectId"
        and row["tag"] in ("Credential", "Variables")
        and location != "path"
    ):
        return "targetProjectId"
    if (
        name == "projectId"
        and row["method"] == "POST"
        and row["path"].startswith("/promotions/environments/")
    ):
        return "missingProjectId"
    if name == "workflowId" and location != "path":
        return "filterWorkflowId"
    if name == "name" and location == "query":
        return "filterName"
    if row["tag"] == "Evaluation" and name == "status":
        return "testStatus"
    if row["tag"] == "DataTable" and name == "data" and row["path"].endswith("/rows"):
        return "rows"
    if name == "policyId" and row["tag"].endswith("TypePolicy"):
        return (
            "nodePolicyId" if row["tag"] == "NodeTypePolicy" else "credentialPolicyId"
        )
    if row["tag"] == "Projects" and name in ("role", "userId"):
        return {"userId": "memberId", "role": "projectRole"}.get(name, name)
    if name == "name" and location == "path":
        return "packageName"
    if name == "tags" and location == "query":
        return "tagName"
    return {
        "resource": "filterResource",
        "operation": "filterOperation",
        "Idempotency-Key": "idempotencyKey",
        "id": "variableId" if location == "path" else "customId",
    }.get(name, name)


def control(key, spec, required, location, literal=False):
    typ = spec.get("type")
    options = spec.get("enum")
    if not options and "anyOf" in spec and all(v.get("enum") for v in spec["anyOf"]):
        options = [k for v in spec["anyOf"] for k in v["enum"]]
    field = {
        "name": key,
        "label": {
            "filterWorkflowId": "Workflow ID",
            "filterName": "Name",
            "missingProjectId": "Missing project",
            "publishIfActive": "Republish if active",
            "isArchived": "Archived",
            "data": "Row data",
            "ollamaOrigin": "Ollama HTTPS origin",
            "remoteUrl": "Git remote URL",
        }.get(key, words(key)),
    }
    if required:
        field["required"] = True
    if key in HELP:
        field["description"] = HELP[key]
    if key in DEFAULTS:
        field["default"] = DEFAULTS[key]
    if key in ("take", "skip") or (typ in ("integer", "number") and location != "path"):
        field.update(type="number")
    elif key in (
        "dryRun",
        "publishIfActive",
        "excludePinnedData",
        "includeData",
        "redactExecutionData",
        "returnData",
    ) or (typ == "boolean" and required):
        field.update(type="boolean")
    elif (options and all(isinstance(v, str) for v in options)) or typ == "boolean":
        choices = options or ["true", "false"]
        field.update(
            type="select", options=[{"label": words(v), "value": v} for v in choices]
        )
        if not required:
            field["options"].insert(0, {"label": "Use n8n default", "value": ""})
    elif (
        key in ("filter", "select")
        or typ in ("object", "array")
        or (not typ and key not in ("newRoleName", "reassignRoleSlug"))
    ):
        field.update(type="code", placeholder="[]" if typ == "array" else "{}")
        if literal:
            field.update(
                runtimeExpression=False,
                description="Literal n8n JSON. Embedded expressions are preserved.",
            )
        else:
            field.update(expression=True, jsonTemplate=True)
    else:
        field.update(
            type="text"
            if key in ("message", "instructions", "description", "content")
            else "string",
            expression=True,
        )
        if key.endswith("Id"):
            field["placeholder"] = "{{ $json.id }}"
    return field


def parameters(op, row):
    result = list(row["params"])
    body = row.get("body", {})
    if not body:
        return result
    if op == "createCredential":
        result.append(["ui", "ollamaOrigin", True, {"type": "string"}])
    if op == "createPromotionEnvironment":
        props = body["oneOf"][0]["properties"]
        return result + [
            ["property", "name", True, props["name"]],
            ["property", "scope", True, props["scope"]],
            [
                "property",
                "direction",
                True,
                {"type": "string", "enum": ["apply", "promote"]},
            ],
            ["property", "providerId", True, props["providerId"]],
            ["ui", "repositoryId", False, {"type": "string"}],
            ["ui", "remoteUrl", True, props["remote"]["properties"]["remoteUrl"]],
            ["ui", "branchName", True, props["settings"]["properties"]["branchName"]],
        ]
    if "oneOf" in body:
        if row["tag"] == "LogStreaming":
            body = body["oneOf"][1]  # syslog only
            assert body["properties"]["type"]["enum"] == ["syslog"]
        else:
            return result + [["body", "payload", True, body]]
    if body.get("type") == "array":
        return result + [["body", "tagIds", True, body]]
    for key, spec in body.get("properties", {}).items():
        if spec.get("readOnly") or not spec:
            continue
        if op == "updateLdapConfiguration":
            if key in ("bindingAdminPassword", "allowUnauthorizedCerts"):
                continue
            if key == "connectionSecurity":
                spec = dict(spec, enum=["tls", "startTls"])
            if key == "connectionPort":
                spec = dict(spec, minimum=1, maximum=65535)
        if key in (
            "auth",
            "exporterHeaders",
            "clientSecret",
            "signingPrivateKey",
            "signingCertificate",
            "metadata",
        ):
            continue
        if op in ("createCredential", "updateCredential") and key in (
            "type",
            "data",
            "isPartialData",
        ):
            continue
        if key in (
            "entityID",
            "returnUrl",
            "envManagedFields",
            "publishedPersonalWorkflowsCount",
            "sharedPersonalWorkflowsCount",
            "sharedPersonalCredentialsCount",
        ):
            continue
        if op == "updateSkill" and key in (
            "id",
            "source",
            "latestVersion",
            "createdAt",
            "updatedAt",
        ):
            continue
        if row["tag"] == "LogStreaming" and key == "type":
            continue
        result.append(["property", key, key in body.get("required", []), spec])
    return result


def build_form(group, entries):
    resources, actions, fields, plans = {}, [], {}, {}
    routes = lookups(group)
    routes["filterWorkflowId"] = routes["workflowId"]

    def add(op, field, **when):
        name = field["name"]
        if (
            name in fields
            and {k: v for k, v in fields[name].items() if k != "showIf"} != field
        ):
            name += op[0].upper() + op[1:]
            field["name"] = name
        if name not in fields:
            fields[name] = dict(field, showIf=dict(operation=[], **when))
        fields[name]["showIf"]["operation"].append(op)
        return name

    for op, row in entries:
        res = resource(row)
        resources[res] = {
            "openTelemetry": "OpenTelemetry",
            "projectLimit": "Project limit",
            "limitPolicy": "Limit policy",
            "scopeLimit": "Scope policy",
        }.get(res, words(res))
        action = {"value": op, "label": title(op, row), "parents": [res]}
        if op in ("publishWorkflow", "unpublishWorkflow", "getWorkflowHistory"):
            action["aliases"] = [
                {
                    "publishWorkflow": "activate",
                    "unpublishWorkflow": "deactivate",
                    "getWorkflowHistory": "history",
                }[op]
            ]
        actions.append(action)
        confirm = op.startswith(RISK) or (
            row["method"] != "GET"
            and group in ("policies", "settings", "access", "limits")
        )
        raw = group not in ("settings", "projects", "access", "agents") and op not in (
            "getExecution",
            "getExecutions",
        )
        plan = {
            "resource": res,
            "method": row["method"],
            "path": row["path"],
            "scope": row["scope"],
            "inputs": [],
            "raw": raw,
            "list": row.get("list", False),
            "required": row.get("required", False),
        }
        plans[op] = plan
        if (
            op == "stopManyExecutions"
            or group == "api"
            and any(
                n == "workflowId" and loc == "path" for loc, n, _, _ in row["params"]
            )
        ):
            add(op, control("projectId", {"type": "string"}, False, "ui"))
        if group == "api" and any(n == "executionId" for loc, n, _, _ in row["params"]):
            add(op, control("projectId", {"type": "string"}, False, "ui"))
            add(
                op,
                control("workflowId", {"type": "string"}, True, "ui")
                | {
                    "name": "executionWorkflowId",
                    "required": False,
                    "label": "Filter runs by workflow",
                },
            )
            routes["executionWorkflowId"] = routes["workflowId"]
            routes["executionId"]["query"]["workflowId"]["field"] = (
                "executionWorkflowId"
            )
        if op == "createPromotionEnvironment":
            add(
                op,
                {
                    "name": "createBranchOnPromotion",
                    "label": "Create a branch for each promotion",
                    "type": "boolean",
                    "default": True,
                },
                direction=["promote"],
            )
        single = {
            "updateWorkflowTags": ("singleTagId", "Replace with one tag"),
            "assignExecutionLimitPolicyProjects": (
                "singleProjectId",
                "Assign one project",
            ),
            "unassignExecutionLimitPolicyProjects": (
                "assignedProjectId",
                "Remove one assigned project",
            ),
        }.get(op)
        if single:
            plan["single"] = single[0]
            add(
                op,
                {
                    "name": single[0],
                    "label": single[1],
                    "type": "string",
                    "expression": True,
                    "description": "Choose one, or leave empty and supply the list below.",
                },
            )
        for loc, name, required, spec in parameters(op, row):
            key = field_key(row, loc, name)
            if op == "createPromotionEnvironment" and name == "providerId":
                key = "promotionProviderId"
            literal = row["tag"] == "Workflow" and key in LITERAL
            if key == "filter" and res == "row":
                add(op, control("columnName", {"type": "string"}, False, "ui"))
                add(
                    op,
                    {
                        "name": "condition",
                        "label": "Condition",
                        "type": "select",
                        "default": "eq",
                        "options": [
                            {"value": k, "label": v}
                            for k, v in zip(
                                [
                                    "eq",
                                    "neq",
                                    "like",
                                    "ilike",
                                    "gt",
                                    "gte",
                                    "lt",
                                    "lte",
                                ],
                                [
                                    "Equals",
                                    "Does not equal",
                                    "Like",
                                    "Like (ignore case)",
                                    "Greater than",
                                    "At least",
                                    "Less than",
                                    "At most",
                                ],
                            )
                        ],
                    },
                )
                add(
                    op,
                    {
                        "name": "matchValue",
                        "label": "Match value",
                        "type": "string",
                        "expression": True,
                        "placeholder": "{{ $json.orderId }}",
                    },
                )
                plan["rowFilter"] = True
            field = control(
                key,
                spec,
                required
                and key != "filter"
                and not (single and name in ("tagIds", "projectIds")),
                loc,
                literal,
            )
            if op == "updateLdapConfiguration" and key == "loginEnabled":
                field.update(
                    name="ldapLoginEnabled",
                    label="LDAP sign-in",
                    type="select",
                    runtimeExpression=False,
                    options=[
                        {"label": "Enable", "value": "true"},
                        {
                            "label": "Disable and delete LDAP identities",
                            "value": "false",
                        },
                    ],
                    description="Disabling deletes LDAP identities and stops synchronization. Make sure another sign-in method works.",
                )
            if key == "repositoryId" and loc == "ui":
                field["name"] = "branchRepositoryId"
                routes["branchName"]["path"] = routes["branchName"]["path"].replace(
                    "{repositoryId}", "{branchRepositoryId}"
                )
                field.update(
                    label="Repository for branch suggestions",
                    description="Optional numeric GitLab ID. The remote URL is saved separately.",
                )
            if key == "filterWorkflowId":
                field["description"] = HELP["workflowId"]
            if key == "status" and op != "getExecutions":
                field.pop("description", None)
            if literal:
                add(
                    op,
                    {
                        "name": "mapDefinition",
                        "label": "Map workflow JSON from input",
                        "type": "boolean",
                        "runtimeExpression": False,
                        "default": False,
                    },
                )
                mapped = control("mapped" + key.capitalize(), spec, required, loc)
                mapped.update(label=words(key), placeholder="{{ $json." + name + " }}")
                add(op, mapped, mapDefinition=["true"])
            actual = add(op, field, **({"mapDefinition": ["false"]} if literal else {}))
            if key in routes:
                routes[actual] = routes[key]
            plan["inputs"].append(
                {
                    "key": actual,
                    "name": name,
                    "location": loc,
                    "required": required,
                    "spec": spec,
                    "control": field["type"],
                    "literal": literal,
                    "mapped": mapped["name"] if literal else None,
                    "render": field.get("expression", False),
                    "default": field.get("default"),
                }
            )
        if "cursor" in [n for _, n, _, _ in row["params"]] or op == "listFolders":
            plan["paging"] = "folder" if op == "listFolders" else "cursor"
            add(
                op,
                {
                    "name": "pages",
                    "label": "Maximum pages",
                    "type": "number",
                    "default": 1,
                    "runtimeExpression": False,
                    "description": "1–10 pages per input. Use page output to resume.",
                },
            )
        if plan["list"]:
            add(
                op,
                {
                    "name": "keepPage",
                    "label": "Keep page and pagination details",
                    "type": "boolean",
                    "default": False,
                    "runtimeExpression": False,
                },
            )
        if op == "updateLdapConfiguration":
            add(
                op,
                {
                    "name": "confirmDeleteLdapIdentities",
                    "type": "boolean",
                    "label": "Delete stored LDAP identities and disable sync",
                    "runtimeExpression": False,
                    "default": False,
                    "confirmationFor": "operation",
                },
                ldapLoginEnabled=["false"],
            )
        if confirm:
            key = "confirm" + op[0].upper() + op[1:]
            plan["confirm"] = key
            add(
                op,
                {
                    "name": key,
                    "label": "Confirm: " + action["label"],
                    "type": "boolean",
                    "default": False,
                    "runtimeExpression": False,
                    "confirmationFor": "operation",
                    "description": (IMPACT | RESTRICTED).get(
                        op,
                        "Applies to each input. Check the target and scope before running.",
                    ),
                },
            )
        if raw:
            add(
                op,
                {
                    "name": "useRawData",
                    "label": "Raw data (full response)",
                    "type": "boolean",
                    "runtimeExpression": False,
                    "default": False,
                    "description": "One item per request with status, headers and body.",
                },
            )

    def priority(k):
        if k in (
            "columnName",
            "condition",
            "matchValue",
            "filterWorkflowId",
            "versionId",
            "singleTagId",
            "singleProjectId",
            "assignedProjectId",
        ):
            return 1
        if k == "filter":
            return 4
        if k in (
            "dryRun",
            "returnData",
            "includeData",
            "redactExecutionData",
            "ignoreDataSizeLimit",
        ):
            return 5
        if k == "projectId":
            return -2
        if k in (
            "promotionEnvironmentId",
            "policyId",
            "promotionProviderId",
            "executionWorkflowId",
        ):
            return -1
        if k.startswith("repositoryId") or k == "branchRepositoryId":
            return 0
        if k == "createBranchOnPromotion":
            return 4
        if k in ("useRawData", "keepPage", "pages"):
            return 8
        if k.startswith("confirm"):
            return 7
        if k in (
            "projectId",
            "workflowId",
            "dataTableId",
            "agentId",
            "mapDefinition",
        ):
            return 0
        if k in ("idempotencyKey", "limit", "cursor", "skip", "take"):
            return 6
        return 1 if fields[k].get("required") else 3

    selectors = [
        {
            "name": "resource",
            "label": "Resource",
            "type": "select",
            "searchable": True,
            "required": True,
            "runtimeExpression": False,
            "options": [{"value": k, "label": v} for k, v in resources.items()],
        },
        {
            "name": "operation",
            "label": "Operation",
            "type": "select",
            "searchable": True,
            "required": True,
            "runtimeExpression": False,
            "dependsOn": "resource",
            "options": actions,
        },
    ]
    if group == "api":
        selectors[0]["default"], selectors[1]["default"] = "workflow", "getWorkflows"
        selectors[0]["options"].sort(
            key=lambda o: ["workflow", "execution", "evaluation", "tag"].index(
                o["value"]
            )
        )
    for f in fields.values():
        f["showIf"]["operation"] = list(dict.fromkeys(f["showIf"]["operation"]))
        if f["name"] == "keepPage":
            f["description"] = (
                "Keep the page and its paging metadata together instead of returning each record separately."
            )
        if f["showIf"].get("mapDefinition") == ["true"]:
            f["description"] = (
                "Map the entire workflow property from input, e.g. " + f["placeholder"]
            )
    for key, description in FIELD_HELP[group].items():
        fields[key]["description"] = description
    if group == "policies":
        fields["rules"]["placeholder"] = RULES_EXAMPLE
    elif group == "limits":
        fields["payload"]["placeholder"] = LIMIT_EXAMPLE
    elif group == "projects":
        fields["select"]["placeholder"] = '["id","name"]'
    form = {
        "fields": selectors + [fields[k] for k in sorted(fields, key=priority)],
        "lookups": {k: routes[k] for k in fields if k in routes},
    }
    if not form["lookups"]:
        del form["lookups"]
    if any("paging" in p for p in plans.values()):
        form["pagedReads"] = True
    return form, plans


def build():
    groups = defaultdict(list)
    assert len(ROWS) == len({(a["path"], a["method"]) for a in ROWS.values()}) == 227
    assert BLOCKED.keys() <= ROWS.keys()
    for op, row in ROWS.items():
        if op not in BLOCKED:
            (group,) = [
                k for k, (_, tags) in GROUPS.items() if row["tag"] in tags.split()
            ]
            groups[group].append((op, row))
    forms, plans = {}, {}
    for group, (title_, _) in GROUPS.items():
        form, group_plans = build_form(group, groups[group])
        kind = "n8n." + group
        forms[kind] = (title_, form)
        size = len(compact(form).encode())
        print(
            kind,
            len(group_plans),
            "actions,",
            size,
            "bytes,",
            len(form.get("lookups", {})),
            "lookups",
        )
        assert size <= 32768 and len(form.get("lookups", {})) <= 16, kind
        for op, plan in group_plans.items():
            plans[op] = dict(kind=kind, **plan)
    return forms, plans


def generate(out, write):
    forms, plans = build()
    version = tomllib.loads(Path("Cargo.toml").read_text())["package"]["version"]
    kinds = compact(list(forms))
    manifest = f'''# Generated by catalog.py
id = "n8n"
version = "{version}"
protocol = "0.3.0"
icon = "plugin:route"
hosts = []
hosts_from_credentials = true
tenant_hosts = true
kinds = {kinds}

[icons]
route = "icons/route.svg"

[[credential_types]]
id = "connection"
label = "n8n API"
expose = true
service_url = {{ label = "n8n API base URL", path = true, placeholder = "https://automation.example.org/n8n/api/v1", description = "Include any proxy prefix and /api/v1. Use HTTPS." }}
fields = [{{ name = "api_key", label = "API key", secret = true, description = "Create a scoped key in n8n under Settings → n8n API." }}]
auth = {{ kind = "header", name = "X-N8N-API-KEY", value = "api_key" }}
test_path = "/discover"

[[credential_bindings]]
type = "connection"
required = true
kinds = {kinds}
'''
    rust = "const FORMS: &[(&str, &str, &str)] = &[\n"
    for kind, (name, form) in forms.items():
        label = "n8n" if kind == "n8n.api" else "n8n · " + name
        rust += f'("{kind}", "{label}", r###"{compact(form)}"###),\n'
        requires = ["batch", "expressions", "http", "dependent-choices"]
        if form.get("pagedReads"):
            requires.append("paged-reads")
        requires.extend("choices:" + k for k in form.get("lookups", {}))
        manifest += f'\n[execution."{kind}"]\nautomatic_retry = false\nrequires = {compact(requires)}\n'
    rust += "];\nfn plan_json(op: &str) -> Option<&'static str> { match op {\n"
    for op, plan in plans.items():
        rust += f'"{op}" => Some(r###"{compact(plan)}"###),\n'
    rust += "_ => None, } }\n"
    if out:
        (out / "catalog.rs").write_text(rust)
    docs = [
        "# n8n Public API coverage",
        "",
        f"Generated from the pinned contract. {len(plans)} actions, including {len(RESTRICTED)} restricted variants. {len(BLOCKED)} blocked operations. Available means a plugin action exists; live support depends on scopes, role, edition and n8n version.",
        "",
        "Response describes the API body before plugin filtering. A page contains a `data` array. Use the operation ID to find the frozen example in `wire.jsonl`.",
        "",
        "| Node / resource | Action | Operation ID | Request | API key scope | Response | Documented errors | Support |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for op, row in ROWS.items():
        state = (
            "Blocked: " + BLOCKED[op]
            if op in BLOCKED
            else "Restricted: " + RESTRICTED[op]
            if op in RESTRICTED
            else "Available"
        )
        shape = "page" if row.get("list") else " or ".join(row.get("shapes", ["empty"]))
        if row.get("response") == "application/gzip":
            shape = "gzip"
        docs.append(
            f"| {plans.get(op, {}).get('kind', '—')} / {words(resource(row))} | {title(op, row)} | `{op}` | `{row['method']} {row['path']}` | {row['scope'] or 'Authenticated'} | {row['status']} {shape} | {', '.join(row['errors']) or '—'} | {state} |"
        )
    for name, body in [
        ("manifest.toml", manifest),
        ("OPERATIONS.md", "\n".join(docs) + "\n"),
    ]:
        if write:
            Path(name).write_text(body)
        elif Path(name).read_text() != body:
            raise SystemExit(f"Run python3 catalog.py --write to refresh {name}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    generate(args.out, args.write)
