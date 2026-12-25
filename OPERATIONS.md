# n8n Public API coverage

Generated from the pinned contract. 221 actions, including 16 restricted variants. 6 blocked operations. Available means a plugin action exists; live support depends on scopes, role, edition and n8n version.

Response describes the API body before plugin filtering. A page contains a `data` array. Use the operation ID to find the frozen example in `wire.jsonl`.

| Node / resource | Action | Operation ID | Request | API key scope | Response | Documented errors | Support |
|---|---|---|---|---|---|---|---|
| n8n.instance / Audit | Generate | `generateAudit` | `POST /audit` | securityAudit:generate | 200 object or array | 400, 401, 403, 409, 415, 422, 429, 500 | Available |
| n8n.agents / Agent | Create | `createAgent` | `POST /agents` | agent:create | 201 object | 400, 401, 403, 404, 409, 415, 422, 429 | Available |
| n8n.agents / Agent | List | `listAgents` | `GET /agents` | agent:list | 200 page | 400, 401, 403, 429 | Available |
| n8n.agents / Agent | Get | `getAgent` | `GET /agents/{agentId}` | agent:read | 200 object | 401, 403, 404, 429 | Available |
| n8n.agents / Agent | Update | `updateAgent` | `PUT /agents/{agentId}` | agent:update | 200 object | 400, 401, 403, 404, 409, 415, 429 | Available |
| n8n.agents / Agent | Delete | `deleteAgent` | `DELETE /agents/{agentId}` | agent:delete | 200 object | 401, 403, 404, 429 | Available |
| n8n.agents / Agent | List versions | `listAgentVersions` | `GET /agents/{agentId}/versions` | agent:read | 200 page | 400, 401, 403, 404, 429 | Available |
| n8n.agents / Agent | Get version | `getAgentVersion` | `GET /agents/{agentId}/versions/{versionId}` | agent:read | 200 object | 401, 403, 404, 429 | Available |
| n8n.agents / Agent | Run | `runAgent` | `POST /agents/{agentId}/run` | agent:execute | 200 object | 400, 401, 403, 404, 409, 415, 422, 429 | Available |
| n8n.agents / Agent | Stop agent execution | `stopAgentExecution` | `POST /agents/{agentId}/executions/{executionId}/stop` | agent:execute | 200 object | 400, 401, 403, 404, 409, 422, 429 | Available |
| n8n.agents / Agent | List agent executions | `listAgentExecutions` | `GET /agents/{agentId}/executions` | agent:read | 200 page | 400, 401, 403, 404, 429 | Available |
| n8n.agents / Agent | Publish | `publishAgent` | `POST /agents/{agentId}/publish` | agent:publish | 200 object | 400, 401, 403, 404, 409, 415, 422, 429 | Available |
| n8n.agents / Agent | Unpublish | `unpublishAgent` | `POST /agents/{agentId}/unpublish` | agent:unpublish | 200 object | 401, 403, 404, 409, 429 | Available |
| n8n.agents / Agent | Archive | `archiveAgent` | `POST /agents/{agentId}/archive` | agent:delete | 200 object | 401, 403, 404, 429 | Available |
| n8n.agents / Agent | Unarchive | `unarchiveAgent` | `POST /agents/{agentId}/unarchive` | agent:delete | 200 object | 400, 401, 403, 404, 429 | Available |
| n8n.agents / AI preference | List | `listAiPreferences` | `GET /ai-preferences` | aiPreference:list | 200 page | 400, 401, 403, 404, 429 | Available |
| n8n.agents / AI preference | Create | `createAiPreference` | `POST /ai-preferences` | aiPreference:create | 201 object | 400, 401, 403, 404, 409, 415, 422, 429 | Available |
| n8n.agents / AI preference | Get | `getAiPreference` | `GET /ai-preferences/{aiPreferenceId}` | aiPreference:read | 200 object | 401, 403, 404, 429 | Available |
| n8n.agents / AI preference | Update | `updateAiPreference` | `PUT /ai-preferences/{aiPreferenceId}` | aiPreference:update | 200 object | 400, 401, 403, 404, 409, 415, 429 | Available |
| n8n.agents / AI preference | Delete | `deleteAiPreference` | `DELETE /ai-preferences/{aiPreferenceId}` | aiPreference:delete | 204 empty | 401, 403, 404, 429 | Available |
| n8n.instance / Community package | List installed packages | `getInstalledPackages` | `GET /community-packages` | communityPackage:list | 200 array | 400, 401, 403, 429 | Available |
| n8n.instance / Community package | Install package | `installPackage` | `POST /community-packages` | communityPackage:install | 200 object | 400, 401, 403, 409, 415, 422, 429 | Available |
| n8n.instance / Community package | Update package | `updatePackage` | `PATCH /community-packages/{name}` | communityPackage:update | 200 object | 400, 401, 403, 404, 415, 429 | Restricted: Unscoped npm package names only. |
| n8n.instance / Community package | Uninstall package | `uninstallPackage` | `DELETE /community-packages/{name}` | communityPackage:uninstall | 204 empty | 400, 401, 403, 404, 429 | Restricted: Unscoped npm package names only. |
| n8n.policies / Credential type policy | Get instance policy (preview) | `getCredentialTypeInstancePolicy` | `GET /credential-type-policies/instance` | credentialTypePolicy:manage | 200 object | 401, 403, 429, 503 | Available |
| n8n.policies / Credential type policy | Replace instance policy (preview) | `putCredentialTypeInstancePolicy` | `PUT /credential-type-policies/instance` | credentialTypePolicy:manage | 200 object | 400, 401, 403, 409, 415, 429, 503 | Available |
| n8n.policies / Credential type policy | Get project policy (preview) | `getCredentialTypeProjectPolicy` | `GET /credential-type-policies/projects/{projectId}` | credentialTypePolicy:manage | 200 object | 401, 403, 429, 503 | Available |
| n8n.policies / Credential type policy | Replace project policy (preview) | `putCredentialTypeProjectPolicy` | `PUT /credential-type-policies/projects/{projectId}` | credentialTypePolicy:manage | 200 object | 400, 401, 403, 404, 409, 415, 429, 503 | Available |
| n8n.policies / Credential type policy | List policy documents (preview) | `listCredentialTypePolicyDocuments` | `GET /credential-type-policies/policies` | credentialTypePolicy:manage | 200 page | 400, 401, 403, 429, 503 | Available |
| n8n.policies / Credential type policy | Create policy document (preview) | `createCredentialTypePolicyDocument` | `POST /credential-type-policies/policies` | credentialTypePolicy:manage | 201 object | 400, 401, 403, 409, 415, 422, 429, 503 | Available |
| n8n.policies / Credential type policy | Get policy document (preview) | `getCredentialTypePolicyDocument` | `GET /credential-type-policies/policies/{policyId}` | credentialTypePolicy:manage | 200 object | 401, 403, 404, 429, 503 | Available |
| n8n.policies / Credential type policy | Update policy document (preview) | `updateCredentialTypePolicyDocument` | `PUT /credential-type-policies/policies/{policyId}` | credentialTypePolicy:manage | 200 object | 400, 401, 403, 404, 409, 415, 429, 503 | Available |
| n8n.policies / Credential type policy | Delete policy document (preview) | `deleteCredentialTypePolicyDocument` | `DELETE /credential-type-policies/policies/{policyId}` | credentialTypePolicy:manage | 204 empty | 401, 403, 404, 409, 429, 503 | Available |
| n8n.policies / Credential type policy | Get policy attachments (preview) | `getCredentialTypePolicyAttachments` | `GET /credential-type-policies/scopes/{scopeId}/attachments` | credentialTypePolicy:manage | 200 object | 401, 403, 404, 429, 503 | Available |
| n8n.policies / Credential type policy | Replace policy attachments (preview) | `replaceCredentialTypePolicyAttachments` | `PUT /credential-type-policies/scopes/{scopeId}/attachments` | credentialTypePolicy:manage | 200 object | 400, 401, 403, 404, 409, 415, 429, 503 | Available |
| n8n.projects / Credential | List | `getCredentials` | `GET /credentials` | credential:list | 200 page | 400, 401, 403, 429 | Available |
| n8n.projects / Credential | Create Ollama credential (no key) | `createCredential` | `POST /credentials` | credential:create | 200 object | 400, 401, 403, 404, 409, 415, 422, 429 | Restricted: Ollama without authentication only. Configure keys directly in n8n. |
| n8n.projects / Credential | Get | `getCredential` | `GET /credentials/{credentialId}` | credential:read | 200 object | 401, 403, 404, 429 | Available |
| n8n.projects / Credential | Update metadata | `updateCredential` | `PATCH /credentials/{credentialId}` | credential:update | 200 object | 400, 401, 403, 404, 415, 429 | Restricted: Metadata only; change secrets and type in n8n. |
| n8n.projects / Credential | Delete | `deleteCredential` | `DELETE /credentials/{credentialId}` | credential:delete | 200 object | 401, 403, 404, 429 | Available |
| n8n.projects / Credential | Transfer | `transferCredential` | `PUT /credentials/{credentialId}/transfer` | credential:move | 204 empty | 400, 401, 403, 404, 415, 429 | Available |
| n8n.projects / Credential | Test | `testCredential` | `POST /credentials/{credentialId}/test` | credential:read | 200 object | 401, 403, 404, 429 | Available |
| n8n.projects / Credential | Get credential schema | `getCredentialSchema` | `GET /credentials/schema/{credentialTypeName}` | Authenticated | 200 object | 401, 404, 429 | Available |
| n8n.projects / Credential | List dependencies | `getCredentialDependencies` | `GET /credentials/{credentialId}/dependencies` | credential:read | 200 page | 400, 401, 403, 404, 429 | Available |
| n8n.tables / Data table | List | `listDataTables` | `GET /data-tables` | dataTable:list | 200 page | 400, 401, 403, 429 | Available |
| n8n.tables / Data table | Create | `createDataTable` | `POST /data-tables` | dataTable:create | 201 object | 400, 401, 403, 409, 415, 422, 429 | Available |
| n8n.tables / Data table | Get | `getDataTable` | `GET /data-tables/{dataTableId}` | dataTable:read | 200 object | 401, 403, 404, 429 | Available |
| n8n.tables / Data table | Update | `updateDataTable` | `PATCH /data-tables/{dataTableId}` | dataTable:update | 200 object | 400, 401, 403, 404, 409, 415, 429 | Available |
| n8n.tables / Data table | Delete | `deleteDataTable` | `DELETE /data-tables/{dataTableId}` | dataTable:delete | 204 empty | 401, 403, 404, 429 | Available |
| n8n.tables / Data table | List dependencies | `getDataTableDependencies` | `GET /data-tables/{dataTableId}/dependencies` | dataTable:read | 200 page | 400, 401, 403, 404, 429 | Available |
| n8n.tables / Column | List | `listDataTableColumns` | `GET /data-tables/{dataTableId}/columns` | dataTableColumn:read | 200 array | 401, 403, 404, 429 | Available |
| n8n.tables / Column | Create | `createDataTableColumn` | `POST /data-tables/{dataTableId}/columns` | dataTableColumn:create | 201 object | 400, 401, 403, 404, 409, 415, 422, 429 | Available |
| n8n.tables / Column | Update | `updateDataTableColumn` | `PATCH /data-tables/{dataTableId}/columns/{columnId}` | dataTableColumn:update | 200 object | 400, 401, 403, 404, 409, 415, 429 | Available |
| n8n.tables / Column | Delete | `deleteDataTableColumn` | `DELETE /data-tables/{dataTableId}/columns/{columnId}` | dataTableColumn:delete | 204 empty | 401, 403, 404, 429 | Available |
| n8n.tables / Row | List | `listDataTableRows` | `GET /data-tables/{dataTableId}/rows` | dataTableRow:read | 200 page | 400, 401, 403, 404, 429 | Available |
| n8n.tables / Row | Insert rows | `createDataTableRows` | `POST /data-tables/{dataTableId}/rows` | dataTableRow:create | 200 object or array | 400, 401, 403, 404, 409, 415, 422, 429 | Available |
| n8n.tables / Row | Upsert | `upsertDataTableRow` | `POST /data-tables/{dataTableId}/rows/upsert` | dataTableRow:upsert | 200 boolean or array | 400, 401, 403, 404, 409, 415, 422, 429 | Available |
| n8n.tables / Row | Update matching rows | `updateDataTableRows` | `PATCH /data-tables/{dataTableId}/rows/update` | dataTableRow:update | 200 boolean or array | 400, 401, 403, 404, 415, 429 | Available |
| n8n.tables / Row | Clear all rows permanently | `clearDataTableRows` | `DELETE /data-tables/{dataTableId}/rows/clear` | dataTableRow:delete | 200 object | 401, 403, 404, 429 | Available |
| n8n.tables / Row | Delete matching rows | `deleteDataTableRows` | `DELETE /data-tables/{dataTableId}/rows/delete` | dataTableRow:delete | 200 boolean or array | 400, 401, 403, 404, 429 | Available |
| n8n.instance / Discovery | Get capabilities | `getDiscover` | `GET /discover` | Authenticated | 200 object | 400, 401, 429 | Available |
| n8n.api / Evaluation | List test runs | `getTestRuns` | `GET /workflows/{workflowId}/test-runs` | testRun:list | 200 page | 400, 401, 403, 404, 429 | Available |
| n8n.api / Evaluation | Create test run | `createTestRun` | `POST /workflows/{workflowId}/test-runs` | testRun:create | 201 object | 400, 401, 402, 403, 404, 409, 422, 429 | Available |
| n8n.api / Evaluation | Get test run | `getTestRun` | `GET /workflows/{workflowId}/test-runs/{runId}` | testRun:read | 200 object | 401, 403, 404, 429 | Available |
| n8n.api / Evaluation | List test cases | `getTestCases` | `GET /workflows/{workflowId}/test-runs/{runId}/test-cases` | testRun:read | 200 page | 400, 401, 403, 404, 429 | Available |
| n8n.api / Evaluation | Cancel test run | `cancelTestRun` | `POST /workflows/{workflowId}/test-runs/{runId}/cancel` | testRun:cancel | 202 object | 400, 401, 403, 404, 409, 422, 429 | Available |
| n8n.limits / Limit policy | List (preview) | `listExecutionLimitPolicies` | `GET /execution-limits/policies` | executionLimit:read | 200 page | 400, 401, 403, 429, 503 | Available |
| n8n.limits / Limit policy | Create (preview) | `createExecutionLimitPolicy` | `POST /execution-limits/policies` | executionLimit:update | 201 object | 400, 401, 403, 409, 415, 422, 429, 503 | Available |
| n8n.limits / Limit policy | Get (preview) | `getExecutionLimitPolicy` | `GET /execution-limits/policies/{policyId}` | executionLimit:read | 200 object | 401, 403, 404, 429, 503 | Available |
| n8n.limits / Limit policy | Update (preview) | `updateExecutionLimitPolicy` | `PATCH /execution-limits/policies/{policyId}` | executionLimit:update | 200 object | 400, 401, 403, 404, 409, 415, 429, 503 | Available |
| n8n.limits / Limit policy | Delete (preview) | `deleteExecutionLimitPolicy` | `DELETE /execution-limits/policies/{policyId}` | executionLimit:update | 204 empty | 401, 403, 404, 409, 429, 503 | Available |
| n8n.limits / Limit policy | Duplicate (preview) | `duplicateExecutionLimitPolicy` | `POST /execution-limits/policies/{policyId}/duplicate` | executionLimit:update | 201 object | 400, 401, 403, 404, 409, 415, 422, 429, 503 | Available |
| n8n.limits / Limit policy | List projects (preview) | `listExecutionLimitPolicyProjects` | `GET /execution-limits/policies/{policyId}/projects` | executionLimit:read | 200 page | 400, 401, 403, 404, 429, 503 | Available |
| n8n.limits / Limit policy | Assign projects (preview) | `assignExecutionLimitPolicyProjects` | `POST /execution-limits/policies/{policyId}/projects` | executionLimit:update | 204 empty | 400, 401, 403, 404, 409, 415, 422, 429, 503 | Available |
| n8n.limits / Limit policy | Unassign projects (preview) | `unassignExecutionLimitPolicyProjects` | `DELETE /execution-limits/policies/{policyId}/projects` | executionLimit:update | 204 empty | 400, 401, 403, 404, 429, 503 | Available |
| n8n.limits / Instance limit | Get instance limit (preview) | `getInstanceExecutionLimit` | `GET /execution-limits/instance` | executionLimit:read | 200 object | 401, 403, 429, 503 | Available |
| n8n.limits / Instance limit | Replace instance limit (preview) | `putInstanceExecutionLimit` | `PUT /execution-limits/instance` | executionLimit:update | 200 object | 400, 401, 403, 415, 429, 503 | Available |
| n8n.limits / Instance limit | Get instance execution usage (preview) | `getInstanceExecutionUsage` | `GET /execution-limits/instance/usage` | executionLimit:read | 200 object | 401, 403, 429, 503 | Available |
| n8n.limits / Project limit | List project execution usage (preview) | `listProjectExecutionUsage` | `GET /execution-limits/projects/usage` | executionLimit:read | 200 page | 400, 401, 403, 429, 503 | Available |
| n8n.limits / Project limit | Get project execution usage (preview) | `getProjectExecutionUsage` | `GET /execution-limits/projects/{projectId}/usage` | executionLimit:read | 200 object | 401, 403, 404, 429, 503 | Available |
| n8n.limits / Project limit | Get project limit (preview) | `getProjectExecutionLimit` | `GET /execution-limits/projects/{projectId}` | executionLimit:read | 200 object | 401, 403, 404, 429, 503 | Available |
| n8n.limits / Project limit | Set project limit (preview) | `putProjectExecutionLimit` | `PUT /execution-limits/projects/{projectId}` | executionLimit:update | 200 object | 400, 401, 403, 404, 415, 429, 503 | Available |
| n8n.limits / Project limit | Remove project limit (preview) | `deleteProjectExecutionLimit` | `DELETE /execution-limits/projects/{projectId}` | executionLimit:update | 204 empty | 400, 401, 403, 404, 429, 503 | Available |
| n8n.limits / Scope limit | Get assigned policy (preview) | `getExecutionLimitScopePolicy` | `GET /execution-limits/scopes/{scope}` | executionLimit:read | 200 object | 400, 401, 403, 429, 503 | Available |
| n8n.limits / Scope limit | Set policy (preview) | `putExecutionLimitScopePolicy` | `PUT /execution-limits/scopes/{scope}` | executionLimit:update | 200 object | 400, 401, 403, 404, 415, 429, 503 | Available |
| n8n.api / Execution | List | `getExecutions` | `GET /executions` | execution:list | 200 page | 400, 401, 403, 404, 429 | Available |
| n8n.api / Execution | Get | `getExecution` | `GET /executions/{executionId}` | execution:read | 200 object | 400, 401, 403, 404, 429 | Available |
| n8n.api / Execution | Delete | `deleteExecution` | `DELETE /executions/{executionId}` | execution:delete | 200 object | 400, 401, 403, 404, 429 | Available |
| n8n.api / Execution | Get annotation tags | `getExecutionTags` | `GET /executions/{executionId}/tags` | executionTags:list | 200 array | 400, 401, 403, 404, 429 | Available |
| n8n.api / Execution | Replace annotation tags | `updateExecutionTags` | `PUT /executions/{executionId}/tags` | executionTags:update | 200 array | 400, 401, 403, 404, 415, 429 | Available |
| n8n.api / Execution | Stop multiple runs | `stopManyExecutions` | `POST /executions/stop` | execution:stop | 200 object | 400, 401, 403, 404, 409, 415, 422, 429 | Available |
| n8n.api / Execution | Stop | `stopExecution` | `POST /executions/{executionId}/stop` | execution:stop | 200 object | 400, 401, 403, 404, 409, 422, 429 | Available |
| n8n.api / Execution | Retry | `retryExecution` | `POST /executions/{executionId}/retry` | execution:retry | 200 object | 400, 401, 403, 404, 409, 415, 422, 429 | Available |
| n8n.projects / Folder | List | `listFolders` | `GET /projects/{projectId}/folders` | folder:list | 200 page | 400, 401, 403, 404, 429 | Available |
| n8n.projects / Folder | Create | `createFolder` | `POST /projects/{projectId}/folders` | folder:create | 201 object | 400, 401, 403, 404, 409, 415, 422, 429 | Available |
| n8n.projects / Folder | Get | `getFolder` | `GET /projects/{projectId}/folders/{folderId}` | folder:read | 200 object | 401, 403, 404, 429 | Available |
| n8n.projects / Folder | Update | `updateFolder` | `PATCH /projects/{projectId}/folders/{folderId}` | folder:update | 200 object | 400, 401, 403, 404, 415, 429 | Available |
| n8n.projects / Folder | Delete | `deleteFolder` | `DELETE /projects/{projectId}/folders/{folderId}` | folder:delete | 204 empty | 400, 401, 403, 404, 429 | Available |
| n8n.instance / Insights | Get insights summary | `getInsightsSummary` | `GET /insights/summary` | insights:read | 200 object | 400, 401, 403, 429 | Available |
| n8n.settings / LDAP | Get settings | `getLdapConfiguration` | `GET /settings/ldap` | ldap:manage | 200 object | 401, 403, 429 | Available |
| n8n.settings / LDAP | Replace settings (keep bind password) | `updateLdapConfiguration` | `PUT /settings/ldap` | ldap:manage | 200 object | 400, 401, 403, 415, 429 | Restricted: Preserve the stored bind password. Use a trusted LDAP host with TLS or StartTLS and certificate verification. |
| n8n.settings / LDAP | Get sync status | `getLdapSync` | `GET /settings/ldap/sync` | ldap:sync | 200 page | 400, 401, 403, 429 | Available |
| n8n.settings / LDAP | Run LDAP sync | `runLdapSync` | `POST /settings/ldap/sync` | ldap:sync | 200 object | 400, 401, 403, 409, 415, 422, 429 | Available |
| n8n.settings / Log streaming | List event types | `getLogStreamingEventTypes` | `GET /settings/log-streaming/event-types` | eventBusDestination:list | 200 page | 401, 403, 429 | Available |
| — / Log streaming | Get log streaming destinations | `getLogStreamingDestinations` | `GET /settings/log-streaming/destinations` | eventBusDestination:list | 200 page | 401, 403, 429 | Blocked: Webhook headers and DSNs may be present. |
| n8n.settings / Log streaming | Create syslog destination | `createLogStreamingDestination` | `POST /settings/log-streaming/destinations` | eventBusDestination:create | 200 object | 400, 401, 403, 409, 415, 422, 429 | Restricted: Syslog only. |
| — / Log streaming | Get log streaming destination | `getLogStreamingDestination` | `GET /settings/log-streaming/destinations/{destinationId}` | eventBusDestination:read | 200 object | 401, 403, 404, 429 | Blocked: Webhook headers and DSNs may be present. |
| n8n.settings / Log streaming | Update syslog destination | `updateLogStreamingDestination` | `PUT /settings/log-streaming/destinations/{destinationId}` | eventBusDestination:update | 200 object | 400, 401, 403, 404, 409, 415, 429 | Restricted: Syslog only. |
| n8n.settings / Log streaming | Delete log streaming destination | `deleteLogStreamingDestination` | `DELETE /settings/log-streaming/destinations/{destinationId}` | eventBusDestination:delete | 200 object | 401, 403, 404, 409, 429 | Restricted: Status receipt only. |
| n8n.settings / Log streaming | Test log streaming destination | `testLogStreamingDestination` | `POST /settings/log-streaming/destinations/{destinationId}/test` | eventBusDestination:test | 200 object | 401, 403, 404, 429 | Available |
| — / N8n package | Import package (beta) | `importPackage` | `POST /n8n-packages/import` | workflow:import,agent:import,aiPreference:import,skill:import | 200 object | 400, 401, 403, 404, 409, 413, 415, 422, 429, 500 | Blocked: File upload cannot send required conflictPolicy alongside the file. |
| — / N8n package | Import package selection (beta) | `importPackageSelection` | `POST /n8n-packages/import-selection` | workflow:import,aiPreference:import,skill:import | 200 object | 400, 401, 403, 404, 409, 413, 415, 422, 429, 500 | Blocked: File upload cannot send required selection fields alongside the file. |
| — / N8n package | Export package (beta) | `exportPackage` | `POST /n8n-packages/export` | project:export,workflow:export,agent:export,aiPreference:export,skill:export | 200 gzip | 400, 401, 403, 404, 409, 415, 422, 429 | Blocked: Binary downloads require GET; n8n returns gzip from POST. |
| n8n.policies / Node type policy | Get instance policy (preview) | `getNodeTypeInstancePolicy` | `GET /node-type-policies/instance` | nodeTypePolicy:manage | 200 object | 401, 403, 429, 503 | Available |
| n8n.policies / Node type policy | Replace instance policy (preview) | `putNodeTypeInstancePolicy` | `PUT /node-type-policies/instance` | nodeTypePolicy:manage | 200 object | 400, 401, 403, 409, 415, 429, 503 | Available |
| n8n.policies / Node type policy | Get project policy (preview) | `getNodeTypeProjectPolicy` | `GET /node-type-policies/projects/{projectId}` | nodeTypePolicy:manage | 200 object | 401, 403, 429, 503 | Available |
| n8n.policies / Node type policy | Replace project policy (preview) | `putNodeTypeProjectPolicy` | `PUT /node-type-policies/projects/{projectId}` | nodeTypePolicy:manage | 200 object | 400, 401, 403, 404, 409, 415, 429, 503 | Available |
| n8n.policies / Node type policy | List policy documents (preview) | `listNodeTypePolicyDocuments` | `GET /node-type-policies/policies` | nodeTypePolicy:manage | 200 page | 400, 401, 403, 429, 503 | Available |
| n8n.policies / Node type policy | Create policy document (preview) | `createNodeTypePolicyDocument` | `POST /node-type-policies/policies` | nodeTypePolicy:manage | 201 object | 400, 401, 403, 409, 415, 422, 429, 503 | Available |
| n8n.policies / Node type policy | Get policy document (preview) | `getNodeTypePolicyDocument` | `GET /node-type-policies/policies/{policyId}` | nodeTypePolicy:manage | 200 object | 401, 403, 404, 429, 503 | Available |
| n8n.policies / Node type policy | Update policy document (preview) | `updateNodeTypePolicyDocument` | `PUT /node-type-policies/policies/{policyId}` | nodeTypePolicy:manage | 200 object | 400, 401, 403, 404, 409, 415, 429, 503 | Available |
| n8n.policies / Node type policy | Delete policy document (preview) | `deleteNodeTypePolicyDocument` | `DELETE /node-type-policies/policies/{policyId}` | nodeTypePolicy:manage | 204 empty | 401, 403, 404, 409, 429, 503 | Available |
| n8n.policies / Node type policy | Get policy attachments (preview) | `getNodeTypePolicyAttachments` | `GET /node-type-policies/scopes/{scopeId}/attachments` | nodeTypePolicy:manage | 200 object | 401, 403, 404, 429, 503 | Available |
| n8n.policies / Node type policy | Replace policy attachments (preview) | `replaceNodeTypePolicyAttachments` | `PUT /node-type-policies/scopes/{scopeId}/attachments` | nodeTypePolicy:manage | 200 object | 400, 401, 403, 404, 409, 415, 429, 503 | Available |
| n8n.settings / Open telemetry | Get settings (without headers) | `getOtelSettings` | `GET /settings/otel` | otel:manage | 200 object | 400, 401, 403, 429 | Restricted: Requires n8n 3.7.6 server-side redaction. Exporter headers are omitted. |
| n8n.settings / Open telemetry | Replace settings and clear headers | `updateOtelSettings` | `PUT /settings/otel` | otel:manage | 200 object | 400, 401, 403, 409, 415, 429 | Restricted: No exporter headers. Replaces existing headers with an empty value. |
| n8n.settings / Open telemetry | Send a test trace | `testOtelTrace` | `POST /settings/otel/test-trace` | otel:manage | 200 object | 400, 401, 403, 415, 429 | Restricted: No exporter headers. |
| n8n.projects / Project | List | `getProjects` | `GET /projects` | project:list | 200 page | 400, 401, 403, 429 | Available |
| n8n.projects / Project | Create | `createProject` | `POST /projects` | project:create | 201 object | 400, 401, 403, 409, 415, 422, 429 | Available |
| n8n.projects / Project | Update | `updateProject` | `PUT /projects/{projectId}` | project:update | 204 empty | 400, 401, 403, 404, 415, 429 | Available |
| n8n.projects / Project | Delete | `deleteProject` | `DELETE /projects/{projectId}` | project:delete | 204 empty | 400, 401, 403, 404, 429 | Available |
| n8n.projects / Project member | List | `getProjectUsers` | `GET /projects/{projectId}/users` | user:list | 200 page | 400, 401, 403, 404, 429 | Available |
| n8n.projects / Project member | Add members | `addUsersToProject` | `POST /projects/{projectId}/users` | project:manageMembers | 201 empty | 400, 401, 403, 404, 409, 415, 422, 429 | Available |
| n8n.projects / Project member | Change member role | `changeUserRoleInProject` | `PATCH /projects/{projectId}/users/{userId}` | project:manageMembers | 204 empty | 400, 401, 403, 404, 415, 429 | Available |
| n8n.projects / Project member | Remove member | `deleteUserFromProject` | `DELETE /projects/{projectId}/users/{userId}` | project:manageMembers | 204 empty | 401, 403, 404, 429 | Available |
| n8n.promotions / Promotion settings | Get promotion settings (beta) | `getPromotionSettings` | `GET /promotions/settings` | promotions:manageEnvironments | 200 object | 401, 403, 429, 503 | Available |
| n8n.promotions / Promotion settings | Update promotion settings (beta) | `updatePromotionSettings` | `PATCH /promotions/settings` | promotions:manageEnvironments | 200 object | 400, 401, 403, 409, 415, 429, 503 | Available |
| n8n.promotions / Provider | Create promotion provider (beta) | `createPromotionProvider` | `POST /promotions/providers` | promotions:manageProviders | 201 object | 400, 401, 403, 409, 415, 422, 429, 503 | Restricted: n8n-generated SSH key only. |
| n8n.promotions / Provider | List (beta) | `getPromotionProviders` | `GET /promotions/providers` | promotions:readProviders | 200 page | 400, 401, 403, 429, 503 | Available |
| n8n.promotions / Provider | Get promotion provider (beta) | `getPromotionProvider` | `GET /promotions/providers/{promotionProviderId}` | promotions:readProviders | 200 object | 401, 403, 404, 429, 503 | Available |
| n8n.promotions / Provider | Update promotion provider (beta) | `updatePromotionProvider` | `PUT /promotions/providers/{promotionProviderId}` | promotions:manageProviders | 200 object | 400, 401, 403, 404, 409, 415, 423, 429, 503 | Restricted: Rename or configure; no token or key exchange. |
| n8n.promotions / Provider | Delete promotion provider (beta) | `deletePromotionProvider` | `DELETE /promotions/providers/{promotionProviderId}` | promotions:manageProviders | 204 empty | 401, 403, 404, 409, 429, 503 | Available |
| n8n.promotions / Provider | List repositories (beta) | `getPromotionProviderRepositories` | `GET /promotions/providers/{promotionProviderId}/repositories` | promotions:manageProviders | 200 page | 400, 401, 403, 404, 429, 503 | Available |
| n8n.promotions / Provider | List branches (beta) | `getPromotionProviderRepositoryBranches` | `GET /promotions/providers/{promotionProviderId}/repositories/{repositoryId}/branches` | promotions:manageProviders | 200 page | 400, 401, 403, 404, 429, 503 | Restricted: Use a numeric repository ID. |
| n8n.promotions / Environment | Create promotion environment (beta) | `createPromotionEnvironment` | `POST /promotions/environments` | promotions:manageEnvironments | 201 object | 400, 401, 403, 404, 409, 415, 422, 429, 503 | Available |
| n8n.promotions / Environment | List (beta) | `getPromotionEnvironments` | `GET /promotions/environments` | promotions:readEnvironments | 200 page | 400, 401, 403, 429, 503 | Available |
| n8n.promotions / Environment | Get promotion environment (beta) | `getPromotionEnvironment` | `GET /promotions/environments/{promotionEnvironmentId}` | promotions:readEnvironments | 200 object | 401, 403, 404, 429, 503 | Available |
| n8n.promotions / Environment | Update promotion environment (beta) | `updatePromotionEnvironment` | `PUT /promotions/environments/{promotionEnvironmentId}` | promotions:manageEnvironments | 200 object | 400, 401, 403, 404, 409, 415, 423, 429, 503 | Available |
| n8n.promotions / Environment | Delete promotion environment (beta) | `deletePromotionEnvironment` | `DELETE /promotions/environments/{promotionEnvironmentId}` | promotions:manageEnvironments | 204 empty | 401, 403, 404, 423, 429, 503 | Available |
| n8n.promotions / Environment | Connect promotion checkout (beta) | `connectPromotionCheckout` | `POST /promotions/environments/{promotionEnvironmentId}/connect` | promotions:manageEnvironments | 200 object | 400, 401, 403, 404, 409, 422, 423, 429, 503 | Available |
| n8n.promotions / Environment | Disconnect promotion checkout (beta) | `disconnectPromotionCheckout` | `POST /promotions/environments/{promotionEnvironmentId}/disconnect` | promotions:manageEnvironments | 200 object | 401, 403, 404, 423, 429, 503 | Available |
| n8n.promotions / Environment | Get promotion environment projects (beta) | `getPromotionEnvironmentProjects` | `GET /promotions/environments/{promotionEnvironmentId}/projects` | promotions:readEnvironments | 200 object | 401, 403, 404, 429, 503 | Available |
| n8n.promotions / Environment | List missing projects (beta) | `getPromotionEnvironmentMissingProjects` | `GET /promotions/environments/{promotionEnvironmentId}/missing-projects` | promotions:readEnvironments | 200 page | 400, 401, 403, 404, 423, 429, 503 | Available |
| n8n.promotions / Environment | Add project to promotion environment (beta) | `addProjectToPromotionEnvironment` | `POST /promotions/environments/{promotionEnvironmentId}/projects/{projectId}` | promotions:manageEnvironments | 200 object | 400, 401, 403, 404, 409, 422, 423, 429, 503 | Available |
| n8n.promotions / Environment | Remove project from promotion environment (beta) | `removeProjectFromPromotionEnvironment` | `DELETE /promotions/environments/{promotionEnvironmentId}/projects/{projectId}` | promotions:manageEnvironments | 204 empty | 401, 403, 404, 409, 429, 503 | Available |
| n8n.promotions / Environment | Promote package (beta) | `promotePackage` | `POST /promotions/environments/{promotionEnvironmentId}/promote` | promotions:promote | 200 object | 400, 401, 403, 404, 409, 415, 422, 423, 429, 503 | Available |
| n8n.promotions / Environment | Check before promoting (beta) | `getPromoteCheck` | `GET /promotions/environments/{promotionEnvironmentId}/promote/check` | promotions:promote | 200 object | 400, 401, 403, 404, 429, 503 | Available |
| n8n.promotions / Environment | Apply package (beta) | `applyPackage` | `POST /promotions/environments/{promotionEnvironmentId}/apply` | promotions:apply | 200 object | 400, 401, 403, 404, 409, 415, 422, 423, 429, 503 | Available |
| n8n.promotions / Environment | Continue after review (beta) | `continueApplyPackage` | `POST /promotions/environments/{promotionEnvironmentId}/apply/continue` | promotions:apply | 200 object | 400, 401, 403, 404, 409, 415, 422, 423, 429, 503 | Available |
| n8n.promotions / Environment | Preview changes (beta) | `getInstanceApplyChanges` | `GET /promotions/environments/{promotionEnvironmentId}/changes` | promotions:apply | 200 object | 400, 401, 403, 404, 423, 429, 503 | Available |
| n8n.promotions / Environment | Review change details (beta) | `getInstanceApplyChangeDetails` | `POST /promotions/environments/{promotionEnvironmentId}/changes/details` | promotions:apply | 200 object | 400, 401, 403, 404, 409, 415, 422, 423, 429, 503 | Available |
| n8n.promotions / Project promotion | Get promotion changes (beta) | `getPromotionChanges` | `GET /promotions/projects/{projectId}/changes/{direction}` | promotions:promote,promotions:apply | 200 object | 400, 401, 403, 404, 409, 423, 429, 503 | Available |
| n8n.promotions / Project promotion | Get promotion change details (beta) | `getPromotionChangeDetails` | `POST /promotions/projects/{projectId}/changes/{direction}/details` | promotions:promote,promotions:apply | 200 object | 400, 401, 403, 404, 409, 415, 422, 423, 429, 503 | Available |
| n8n.promotions / Project promotion | Promote project selection (beta) | `promoteProjectSelection` | `POST /promotions/projects/{projectId}/promote` | promotions:promote | 200 object | 400, 401, 403, 404, 409, 415, 422, 423, 429, 503 | Available |
| n8n.promotions / Project promotion | Apply project selection (beta) | `applyProjectSelection` | `POST /promotions/projects/{projectId}/apply` | promotions:apply | 200 object | 400, 401, 403, 404, 409, 415, 422, 423, 429, 503 | Available |
| n8n.promotions / Project promotion | Continue apply project selection (beta) | `continueApplyProjectSelection` | `POST /promotions/projects/{projectId}/apply/continue` | promotions:apply | 200 object | 400, 401, 403, 404, 409, 415, 422, 423, 429, 503 | Available |
| n8n.promotions / Review | List (beta) | `getPromotionReviews` | `GET /promotions/reviews` | promotions:readReviews | 200 page | 400, 401, 403, 429, 503 | Available |
| n8n.promotions / Review | Get (beta) | `getPromotionReview` | `GET /promotions/reviews/{promotionReviewId}` | promotions:readReviews | 200 object | 401, 403, 404, 429, 503 | Available |
| n8n.settings / Rate limits | Get rate limit settings | `getRateLimitSettings` | `GET /settings/rate-limits` | securitySettings:manage | 200 object | 400, 401, 403, 429 | Available |
| n8n.settings / Rate limits | Update rate limit settings | `updateRateLimitSettings` | `PUT /settings/rate-limits` | securitySettings:manage | 200 object | 400, 401, 403, 409, 415, 429 | Available |
| n8n.access / Role mapping | List rules | `getRoleMappingRules` | `GET /role-mapping-rules` | roleMappingRule:list | 200 page | 400, 401, 403, 429 | Available |
| n8n.access / Role mapping | Create | `createRoleMappingRule` | `POST /role-mapping-rules` | roleMappingRule:create | 201 object | 400, 401, 403, 404, 409, 415, 422, 429 | Available |
| n8n.access / Role mapping | Move | `moveRoleMappingRule` | `POST /role-mapping-rules/{roleMappingRuleId}/move` | roleMappingRule:update | 200 object | 400, 401, 403, 404, 409, 415, 422, 429 | Available |
| n8n.access / Role mapping | Update | `updateRoleMappingRule` | `PATCH /role-mapping-rules/{roleMappingRuleId}` | roleMappingRule:update | 200 object | 400, 401, 403, 404, 415, 429 | Available |
| n8n.access / Role mapping | Delete | `deleteRoleMappingRule` | `DELETE /role-mapping-rules/{roleMappingRuleId}` | roleMappingRule:delete | 200 object | 401, 403, 404, 429 | Available |
| n8n.access / Role | List | `getAllRoles` | `GET /roles` | role:list | 200 object | 400, 401, 403, 429 | Available |
| n8n.access / Role | Create | `createRole` | `POST /roles` | role:manage,role:manageProject | 201 object | 400, 401, 403, 409, 415, 422, 429 | Available |
| n8n.access / Role | Get | `getRole` | `GET /roles/{roleSlug}` | role:read | 200 object | 400, 401, 403, 404, 429 | Available |
| n8n.access / Role | Update | `updateRole` | `PUT /roles/{roleSlug}` | role:manage,role:manageProject | 200 object | 400, 401, 403, 404, 415, 429 | Available |
| n8n.access / Role | Delete | `deleteRole` | `DELETE /roles/{roleSlug}` | role:manage,role:manageProject | 200 object | 400, 401, 403, 404, 429 | Available |
| n8n.settings / Security policy | Get | `getSecurityPolicy` | `GET /settings/security-policy` | securitySettings:manage | 200 object | 401, 403, 429 | Available |
| n8n.settings / Security policy | Update | `updateSecurityPolicy` | `PUT /settings/security-policy` | securitySettings:manage | 200 object | 400, 401, 403, 409, 415, 429 | Available |
| n8n.agents / Skill | List | `listSkills` | `GET /skills` | skill:list | 200 page | 400, 401, 403, 404, 429 | Available |
| n8n.agents / Skill | Create | `createSkill` | `POST /skills` | skill:create | 201 object | 400, 401, 403, 404, 409, 415, 422, 429 | Available |
| n8n.agents / Skill | Get | `getSkill` | `GET /skills/{skillId}` | skill:read | 200 object | 401, 403, 404, 429 | Available |
| n8n.agents / Skill | Update | `updateSkill` | `PUT /skills/{skillId}` | skill:update | 200 object | 400, 401, 403, 404, 409, 415, 429 | Available |
| n8n.agents / Skill | Delete | `deleteSkill` | `DELETE /skills/{skillId}` | skill:delete | 204 empty | 401, 403, 404, 409, 429 | Available |
| n8n.settings / OIDC | Get OIDC configuration | `getOidcConfiguration` | `GET /settings/sso/oidc` | oidc:manage | 200 object | 401, 403, 429 | Available |
| n8n.settings / OIDC | Replace settings (keep client secret) | `setOidcConfiguration` | `PUT /settings/sso/oidc` | oidc:manage | 200 object | 400, 401, 403, 409, 415, 429 | Restricted: Keep existing client secret. |
| n8n.instance / Source control | Get source control status | `getSourceControlStatus` | `GET /source-control/status` | sourceControl:read | 200 page | 400, 401, 403, 429 | Available |
| n8n.instance / Source control | Push | `pushSourceControl` | `POST /source-control/push` | sourceControl:push | 200 page | 400, 401, 403, 409, 415, 422, 429 | Available |
| n8n.instance / Source control | Pull | `pullSourceControl` | `POST /source-control/pull` | sourceControl:pull | 200 array | 400, 401, 403, 409, 415, 422, 429 | Available |
| n8n.settings / SAML | Get SAML configuration | `getSamlConfiguration` | `GET /settings/sso/saml` | saml:manage | 200 object | 401, 403, 429 | Available |
| n8n.settings / SAML | Replace settings (keep signing material) | `updateSamlConfiguration` | `PUT /settings/sso/saml` | saml:manage | 200 object | 400, 401, 403, 409, 415, 429 | Restricted: Keep existing signing material and metadata. |
| n8n.api / Tag | List | `getTags` | `GET /tags` | tag:list | 200 page | 400, 401, 403, 429 | Available |
| n8n.api / Tag | Create | `createTag` | `POST /tags` | tag:create | 201 object | 400, 401, 403, 409, 415, 422, 429 | Available |
| n8n.api / Tag | Get | `getTag` | `GET /tags/{tagId}` | tag:read | 200 object | 401, 403, 404, 429 | Available |
| n8n.api / Tag | Update | `updateTag` | `PUT /tags/{tagId}` | tag:update | 200 object | 400, 401, 403, 404, 409, 415, 429 | Available |
| n8n.api / Tag | Delete | `deleteTag` | `DELETE /tags/{tagId}` | tag:delete | 200 object | 401, 403, 404, 429 | Available |
| n8n.access / User | List | `getUsers` | `GET /users` | user:list | 200 page | 400, 401, 403, 404, 429 | Available |
| — / User | Create | `createUser` | `POST /users` | user:create | 201 array | 400, 401, 403, 409, 415, 422, 429 | Blocked: Invitation links can grant access; response also carries per-user failures. |
| n8n.access / User | Get | `getUser` | `GET /users/{userId}` | user:read | 200 object | 400, 401, 403, 404, 429 | Available |
| n8n.access / User | Delete | `deleteUser` | `DELETE /users/{userId}` | user:delete | 204 empty | 400, 401, 403, 404, 429 | Available |
| n8n.access / User | Change role | `changeRole` | `PATCH /users/{userId}/role` | user:changeRole | 204 empty | 400, 401, 403, 404, 415, 429 | Available |
| n8n.projects / Variable | List | `getVariables` | `GET /variables` | variable:list | 200 page | 400, 401, 403, 429 | Available |
| n8n.projects / Variable | Create | `createVariable` | `POST /variables` | variable:create | 201 empty | 400, 401, 403, 409, 415, 422, 429 | Available |
| n8n.projects / Variable | Update | `updateVariable` | `PUT /variables/{id}` | variable:update | 204 empty | 400, 401, 403, 404, 415, 429 | Available |
| n8n.projects / Variable | Delete | `deleteVariable` | `DELETE /variables/{id}` | variable:delete | 204 empty | 401, 403, 404, 429 | Available |
| n8n.api / Workflow | List | `getWorkflows` | `GET /workflows` | workflow:list | 200 page | 400, 401, 403, 429 | Available |
| n8n.api / Workflow | Create | `createWorkflow` | `POST /workflows` | workflow:create | 200 object | 400, 401, 403, 404, 409, 415, 422, 429 | Available |
| n8n.api / Workflow | Get | `getWorkflow` | `GET /workflows/{workflowId}` | workflow:read | 200 object | 400, 401, 403, 404, 429 | Available |
| n8n.api / Workflow | Update | `updateWorkflow` | `PUT /workflows/{workflowId}` | workflow:update | 200 object | 400, 401, 403, 404, 409, 415, 422, 429 | Available |
| n8n.api / Workflow | Delete | `deleteWorkflow` | `DELETE /workflows/{workflowId}` | workflow:delete | 200 object | 401, 403, 404, 409, 429 | Available |
| n8n.api / Workflow | Archive | `archiveWorkflow` | `POST /workflows/{workflowId}/archive` | workflow:delete | 200 object | 401, 403, 404, 429 | Available |
| n8n.api / Workflow | Unarchive | `unarchiveWorkflow` | `POST /workflows/{workflowId}/unarchive` | workflow:delete | 200 object | 400, 401, 403, 404, 429 | Available |
| n8n.api / Workflow | Transfer | `transferWorkflow` | `PUT /workflows/{workflowId}/transfer` | workflow:move | 204 empty | 400, 401, 403, 404, 415, 429 | Available |
| n8n.api / Workflow | Publish | `publishWorkflow` | `POST /workflows/{workflowId}/publish` | workflow:activate | 200 object | 400, 401, 403, 404, 409, 415, 429 | Available |
| n8n.api / Workflow | Unpublish | `unpublishWorkflow` | `POST /workflows/{workflowId}/unpublish` | workflow:deactivate | 200 object | 401, 403, 404, 429 | Available |
| n8n.api / Workflow | Activate (deprecated) | `activateWorkflow` | `POST /workflows/{workflowId}/activate` | workflow:activate | 200 object | 400, 401, 403, 404, 409, 415, 429 | Available |
| n8n.api / Workflow | Deactivate (deprecated) | `deactivateWorkflow` | `POST /workflows/{workflowId}/deactivate` | workflow:deactivate | 200 object | 401, 403, 404, 429 | Available |
| n8n.api / Workflow | List versions | `getWorkflowHistory` | `GET /workflows/{workflowId}/history` | workflow:read | 200 page | 400, 401, 403, 404, 429 | Available |
| n8n.api / Workflow | Get version | `getWorkflowVersion` | `GET /workflows/{workflowId}/versions/{workflowVersionId}` | workflow:read | 200 object | 401, 403, 404, 429 | Available |
| n8n.api / Workflow | Get tags | `getWorkflowTags` | `GET /workflows/{workflowId}/tags` | workflowTags:list | 200 array | 400, 401, 403, 404, 429 | Available |
| n8n.api / Workflow | Replace tags | `updateWorkflowTags` | `PUT /workflows/{workflowId}/tags` | workflowTags:update | 200 array | 400, 401, 403, 404, 415, 429 | Available |
| n8n.api / Workflow | List dependencies | `getWorkflowDependencies` | `GET /workflows/{workflowId}/dependencies` | workflow:read | 200 page | 400, 401, 403, 404, 429 | Available |
| n8n.api / Workflow | Get publication status | `getWorkflowPublicationStatus` | `GET /workflows/{workflowId}/publication-status` | workflow:read | 200 object | 401, 403, 404, 429 | Available |
| n8n.api / Workflow | Get version by legacy path (deprecated) | `getDeprecatedWorkflowVersion` | `GET /workflows/{workflowId}/{workflowVersionId}` | workflow:read | 200 object | 401, 403, 404, 429 | Available |
