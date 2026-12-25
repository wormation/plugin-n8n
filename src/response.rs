use super::*;
use host::HttpResponse;
use serde_json::Map;
use std::collections::BTreeSet;

fn http_error(action: &Action, response: &HttpResponse) -> String {
    let hint = match response.status {
        401 => "Check the selected API key and its expiry",
        403 if action.op == "updateWorkflow" => {
            "A draft may have been saved. Check history and publish permissions before retrying"
        }
        403 => "Check API key scope, project access, role and license",
        404 if action.op == "getWorkflowPublicationStatus" => {
            "Check the workflow. Synchronous instances may not expose publication status"
        }
        404 => "Check the target ID, API base URL and n8n version",
        409 => "Refresh the target and review conflicts or in-progress requests",
        400 | 422 => "Check required fields, types and idempotency key",
        429 => "Rate limit reached. Wait before retrying",
        500.. => "Service error. Verify any changes in n8n before retrying",
        _ => "Check the n8n connection and request",
    };
    let mut message = format!("HTTP {}. {hint}.", response.status);
    if response.status == 403 && !text(&action.plan, "scope").is_empty() {
        message.push_str(&format!(" Scope: {}.", text(&action.plan, "scope")));
    }
    if response.status == 429
        && let Some(seconds) = response
            .headers
            .iter()
            .find(|(k, _)| k.eq_ignore_ascii_case("retry-after"))
            .and_then(|(_, v)| v.parse::<u32>().ok())
    {
        message.push_str(&format!(" Retry after {seconds}s."));
    }
    message
}

fn append(out: &mut Vec<String>, bytes: &mut usize, row: Value) -> Result<()> {
    let item = if row.is_object() {
        row
    } else {
        json!({"value":row})
    }
    .to_string();
    *bytes += item.len();
    if *bytes > 8 * 1024 * 1024 || out.len() >= 10_000 {
        return Err("Result too large. Reduce the page size or number of pages.".into());
    }
    out.push(item);
    Ok(())
}

impl Action<'_> {
    fn emit(
        &self,
        response: HttpResponse,
        mut body: Value,
        out: &mut Vec<String>,
        bytes: &mut usize,
    ) -> Result<()> {
        if self.raw {
            let headers: Map<_, _> = response
                .headers
                .into_iter()
                .filter(|(k, _)| {
                    matches!(
                        k.to_ascii_lowercase().as_str(),
                        "content-type"
                            | "date"
                            | "etag"
                            | "retry-after"
                            | "x-request-id"
                            | "last-modified"
                            | "content-length"
                            | "x-ratelimit-remaining"
                    )
                })
                .map(|(k, v)| (k, v.into()))
                .collect();
            return append(
                out,
                bytes,
                json!({"status":response.status,"headers":headers,"body":body}),
            );
        }
        if self.plan["list"] == true && !self.keep {
            if !body["data"].is_array() {
                return Err("Expected a list in data. Check n8n version.".into());
            }
            body = body["data"].take();
        }
        match body {
            Value::Null => append(out, bytes, json!({})),
            Value::Array(rows) => rows.into_iter().try_for_each(|row| append(out, bytes, row)),
            row => append(out, bytes, row),
        }
    }

    pub fn run(&self, source: &Source) -> Result<Vec<String>> {
        let mut req = self.request(source)?;
        let mut seen: BTreeSet<_> = req
            .query
            .iter()
            .filter(|(k, _)| k == "cursor")
            .map(|(_, v)| v.clone())
            .collect();
        let mut skip = req
            .query
            .iter()
            .find(|(k, _)| k == "skip")
            .and_then(|(_, v)| v.parse::<u64>().ok())
            .unwrap_or(0);
        let mut items = vec![];
        let mut bytes = 0;
        for page in 1..=self.pages {
            let response = host::http_fetch(&req.http(self)).map_err(|_| {
                if self.plan["method"] == "GET" {
                    "Request failed. Check access, timeout and the 2 MiB response limit."
                } else {
                    "Outcome unknown. Inspect n8n before retrying; no automatic replay."
                }
            })?;
            if !(200..300).contains(&response.status) {
                return Err(http_error(self, &response));
            }
            let mut body: Value = if self.op == "deleteLogStreamingDestination" {
                json!({"status":response.status})
            } else if response.body.is_empty() {
                Value::Null
            } else {
                serde_json::from_slice(&response.body)
                    .map_err(|_| "Invalid JSON response. Verify any write in n8n.")?
            };
            if let Some(fields) = body.as_object_mut() {
                match self.op {
                    "getOtelSettings" | "updateOtelSettings" => {
                        // n8n 3.7.6 OtelSettingsService.getSettings blanks each
                        // stored value. Reject incompatible replies and omit names too.
                        if let Some(headers) = fields.remove("exporterHeaders")
                            && !headers.as_str().is_some_and(|s| {
                                s.is_empty()
                                    || s.split(',').all(|entry| {
                                        entry.split_once('=').is_some_and(|(key, value)| {
                                            !key.is_empty()
                                                && (value.is_empty() || value == BLANKING_VALUE)
                                        })
                                    })
                            })
                        {
                            return Err(
                                "Exporter headers were not redacted. Check the n8n version.".into(),
                            );
                        }
                    }
                    "createCredential" | "updateCredential" | "getCredential" => {
                        fields.retain(|key, _| {
                            matches!(
                                key.as_str(),
                                "id" | "name"
                                    | "type"
                                    | "description"
                                    | "isGlobal"
                                    | "isManaged"
                                    | "isResolvable"
                                    | "resolvableAllowFallback"
                                    | "resolverId"
                                    | "createdAt"
                                    | "updatedAt"
                            )
                        });
                    }
                    "getLdapConfiguration" | "updateLdapConfiguration" => {
                        fields.remove("bindingAdminPassword");
                    }
                    "getOidcConfiguration" | "setOidcConfiguration" => {
                        fields.remove("clientSecret");
                    }
                    "getSamlConfiguration" | "updateSamlConfiguration" => {
                        for k in ["signingPrivateKey", "signingCertificate", "metadata"] {
                            fields.remove(k);
                        }
                    }
                    "getWorkflowPublicationStatus" => {
                        fields.remove("errorMessage");
                    }
                    _ => {}
                }
            }
            if self.op != "getCredentialSchema" && validate::sensitive(&body) {
                return Err("Sensitive response withheld. Check the result in n8n.".into());
            }
            if (matches!(
                self.op,
                "testCredential" | "testOtelTrace" | "testLogStreamingDestination"
            ) && (body["success"] == false || body["status"] == "Error"))
                || (self.op == "runAgent"
                    && matches!(text(&body, "status"), "error" | "cancelled" | "interrupted"))
            {
                return Err("n8n reported an unsuccessful operation. Inspect it in n8n.".into());
            }
            let next = match text(&self.plan, "paging") {
                "cursor" if !body["nextCursor"].is_null() => {
                    let cursor = body["nextCursor"]
                        .as_str()
                        .ok_or("Malformed pagination cursor")?;
                    if cursor.is_empty() {
                        None
                    } else {
                        if !seen.insert(cursor.to_owned()) {
                            return Err("n8n repeated a cursor".into());
                        }
                        Some(("cursor", cursor.to_owned()))
                    }
                }
                "folder" => {
                    let count = body["count"].as_u64().ok_or("Missing folder count")?;
                    let rows = body["data"].as_array().ok_or("Missing folder list")?.len() as u64;
                    skip = skip.checked_add(rows).ok_or("Invalid folder offset")?;
                    if skip < count && rows == 0 {
                        return Err("Folder listing stalled".into());
                    }
                    (skip < count).then(|| ("skip", skip.to_string()))
                }
                _ => None,
            };
            self.emit(response, body, &mut items, &mut bytes)?;
            let Some((name, value)) = next else { break };
            if page == self.pages {
                break;
            }
            req.query.retain(|(k, _)| k != name && k != "offset");
            req.query.push((name.into(), value));
        }
        Ok(items)
    }
}
