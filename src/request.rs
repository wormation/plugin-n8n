use super::*;
use host::HttpRequest;
use std::fmt::Write;

pub struct Request {
    url: String,
    pub query: Vec<(String, String)>,
    headers: Vec<(String, String)>,
    body: Option<Vec<u8>>,
}

fn encode(s: &str) -> String {
    let mut out = String::new();
    for b in s.bytes() {
        if b.is_ascii_alphanumeric() || b"-_.~".contains(&b) {
            out.push(b as char);
        } else {
            write!(&mut out, "%{b:02X}").unwrap();
        }
    }
    out
}

fn scalar(value: &Value) -> String {
    value
        .as_str()
        .map_or_else(|| value.to_string(), str::to_owned)
}

impl Request {
    pub fn http(&self, action: &Action) -> HttpRequest {
        let mut url = self.url.clone();
        for (index, (key, value)) in self.query.iter().enumerate() {
            url.push(if index == 0 { '?' } else { '&' });
            url.push_str(&format!("{key}={}", encode(value)));
        }
        HttpRequest {
            method: text(&action.plan, "method").into(),
            url,
            headers: self.headers.clone(),
            body: self.body.clone(),
            max_response_bytes: if action.op == "deleteLogStreamingDestination" {
                0
            } else {
                2 * 1024 * 1024
            },
            timeout_ms: 25_000,
        }
    }
}

impl Action<'_> {
    fn input(&self, field: &Value, source: &Source) -> Result<Option<Value>> {
        let literal = field["literal"] == true;
        let mapped = literal && flag(self.config, "mapDefinition")?;
        let key = text(field, if mapped { "mapped" } else { "key" });
        let name = text(field, "name");
        let loc = text(field, "location");
        let spec = &field["spec"];
        let required = field["required"] == true;
        let supplied = self.config.get(key);
        let empty = supplied.is_none_or(|v| v == "" && (!required || loc != "property"));
        let single = text(&self.plan, "single");
        let mut value = if matches!(name, "tagIds" | "projectIds")
            && !single.is_empty()
            && !text(self.config, single).is_empty()
        {
            if !empty {
                return Err("Use either the single picker or the list".into());
            }
            let selected = self.render(single, source)?;
            let id = selected
                .as_str()
                .filter(|s| !s.trim().is_empty() && !s.contains(','))
                .ok_or("Select a single ID")?;
            if name == "tagIds" {
                json!([{"id":id}])
            } else if loc == "query" {
                json!(id)
            } else {
                json!([id])
            }
        } else if name == "filter"
            && self.plan["rowFilter"] == true
            && !text(self.config, "columnName").is_empty()
        {
            if !empty {
                return Err("Use either a column condition or a JSON filter".into());
            }
            let column = self.render("columnName", source)?;
            if self.config.get("matchValue").is_none_or(|v| v == "") {
                return Err("Provide a match value or a complete JSON filter".into());
            }
            let val = self.render("matchValue", source)?;
            let condition = self
                .config
                .get("condition")
                .and_then(Value::as_str)
                .unwrap_or("eq");
            json!({"type":"and","filters":[{"columnName":column,"condition":condition,"value":val}]})
        } else if empty {
            if !field["default"].is_null() {
                field["default"].clone()
            } else if required {
                return Err(format!("Provide {key}"));
            } else {
                return Ok(None);
            }
        } else if literal && !mapped {
            let value = &self.config[key];
            if let Some(s) = value.as_str() {
                serde_json::from_str(s).map_err(|_| format!("Invalid literal JSON in {key}"))?
            } else {
                value.clone()
            }
        } else if mapped || field["render"] == true {
            self.render(key, source)?
        } else {
            self.config[key].clone()
        };

        if name == "filter" && self.plan["rowFilter"] == true && !validate::filter(&value) {
            return Err("Supply a non-empty row filter with a column, condition and value".into());
        }
        if name == "repositoryId" && !scalar(&value).bytes().all(|b| b.is_ascii_digit()) {
            return Err("Use the numeric repository ID from List repositories".into());
        }
        if loc == "query" && matches!(name, "filter" | "select") {
            if (name == "filter" && !value.is_object()) || (name == "select" && !value.is_array()) {
                return Err(format!("Check JSON shape for {key}"));
            }
            value = Value::String(value.to_string());
        }
        if matches!(name, "skip" | "take" | "limit" | "offset") && loc == "query" {
            let n = value
                .as_u64()
                .ok_or_else(|| format!("{key} must be a whole number"))?;
            if matches!(name, "limit" | "take") && !(1..=250).contains(&n) {
                return Err(format!("{key} must be 1–250"));
            }
        }
        if spec["type"] == "boolean"
            && field["control"] == "select"
            && matches!(value.as_str(), Some("true" | "false"))
        {
            value = Value::Bool(value == "true");
        }
        if field["control"] == "boolean" && !value.is_boolean() {
            return Err(format!("{key} must be a boolean"));
        }
        if loc == "path" && spec["type"] == "integer" && value.is_string() {
            value = json!(
                value
                    .as_str()
                    .unwrap()
                    .parse::<u64>()
                    .map_err(|_| format!("Invalid {key}"))?
            );
        }
        if spec["type"] == "string" && (value.is_number() || (loc == "query" && value.is_boolean()))
        {
            value = Value::String(scalar(&value));
        }
        if !validate::matches(&value, spec)
            || (required
                && value.as_str().is_some_and(|s| s.trim().is_empty())
                && !matches!(
                    self.op,
                    "updateSamlConfiguration"
                        | "updateLdapConfiguration"
                        | "setOidcConfiguration"
                        | "updateOtelSettings"
                        | "testOtelTrace"
                        | "createVariable"
                        | "updateVariable"
                ))
        {
            return Err(format!(
                "Check {key}: invalid type, range or required properties"
            ));
        }
        Ok(Some(value))
    }

    pub fn request(&self, source: &Source) -> Result<Request> {
        let mut req = Request {
            url: format!("{}{}", self.base, text(&self.plan, "path")),
            query: vec![],
            headers: vec![("accept".into(), "application/json".into())],
            body: None,
        };
        let mut body = json!({});
        let mut auxiliary = json!({});
        for field in self.plan["inputs"].as_array().unwrap() {
            let Some(value) = self.input(field, source)? else {
                continue;
            };
            let name = text(field, "name");
            match text(field, "location") {
                "path" => {
                    let segment = scalar(&value);
                    if matches!(segment.trim(), "" | "." | "..")
                        || segment.contains(['/', '\\', ';', '%'])
                        || segment.chars().any(char::is_control)
                    {
                        return Err(format!("Use a single unencoded {name} without slashes"));
                    }
                    req.url = req.url.replace(&format!("{{{name}}}"), &encode(&segment));
                }
                "query" => req.query.push((name.into(), scalar(&value))),
                "header" => req.headers.push(("idempotency-key".into(), scalar(&value))),
                "property" => body[name] = value,
                "ui" => auxiliary[name] = value,
                "body" => body = value,
                _ => return Err("Unknown parameter location".into()),
            }
        }
        if req.url.contains('{') {
            return Err("Missing path value".into());
        }
        if req.query.iter().any(|(k, _)| k == "cursor")
            && req.query.iter().any(|(k, _)| k == "offset")
        {
            return Err("Choose either cursor or offset pagination".into());
        }
        match self.op {
            "updateLdapConfiguration" => {
                let host = text(&body, "connectionUrl");
                if host.is_empty()
                    || host.len() > 253
                    || host.split('.').any(|part| {
                        part.is_empty()
                            || part.len() > 63
                            || part.starts_with('-')
                            || part.ends_with('-')
                            || !part.bytes().all(|b| b.is_ascii_alphanumeric() || b == b'-')
                    })
                {
                    return Err(
                        "Enter a trusted LDAP hostname without a scheme, port or credentials"
                            .into(),
                    );
                }
                if body["loginEnabled"] == false
                    && (!flag(self.config, "confirmDeleteLdapIdentities")?
                        || body["synchronizationEnabled"] != false)
                {
                    return Err(
                        "Turn off synchronization and confirm deletion of LDAP identities first"
                            .into(),
                    );
                }
                body["allowUnauthorizedCerts"] = json!(false);
            }
            "createCredential" => {
                let origin = text(&auxiliary, "ollamaOrigin");
                if !origin.strip_prefix("https://").is_some_and(|host| {
                    host.len() <= 253
                        && host.split('.').all(|label| {
                            !label.is_empty()
                                && label.len() <= 63
                                && !label.starts_with('-')
                                && !label.ends_with('-')
                                && label
                                    .bytes()
                                    .all(|b| b.is_ascii_alphanumeric() || b == b'-')
                        })
                }) {
                    return Err("Enter an HTTPS origin for Ollama without a path, credentials or parameters".into());
                }
                body["type"] = json!("ollamaApi");
                body["data"] = json!({"baseUrl":origin});
            }
            "createPromotionEnvironment" => {
                body["remote"] = json!({"schemaVersion":1,"remoteUrl":auxiliary["remoteUrl"]});
                body["settings"] = if body["direction"] == "apply" {
                    json!({"schemaVersion":1,"branchName":auxiliary["branchName"]})
                } else {
                    let create = self.config.get("createBranchOnPromotion").is_none()
                        || flag(self.config, "createBranchOnPromotion")?;
                    json!({"schemaVersion":1,"baseBranchName":auxiliary["branchName"],"createBranchOnPromotion":create})
                };
            }
            "createPromotionProvider" => body["auth"] = json!({"authType":"ssh-key"}),
            "createLogStreamingDestination" | "updateLogStreamingDestination" => {
                body["type"] = json!("syslog")
            }
            "updateOtelSettings" | "testOtelTrace" => body["exporterHeaders"] = json!(""),
            "updateCredential" if body == json!({}) => {
                return Err("Supply writable credential metadata".into());
            }
            _ => {}
        }
        if matches!(
            self.op,
            "createPromotionEnvironment"
                | "updatePromotionEnvironment"
                | "createPromotionProvider"
                | "updatePromotionProvider"
        ) {
            for url in [&body["remote"]["remoteUrl"], &body["config"]["baseUrl"]]
                .into_iter()
                .filter_map(Value::as_str)
            {
                if url.contains(['?', '#'])
                    || (url.contains('@')
                        && !url.starts_with("git@")
                        && !url.starts_with("ssh://git@"))
                {
                    return Err(
                        "Use a repository URL without embedded credentials or query parameters"
                            .into(),
                    );
                }
            }
        }
        if validate::sensitive(&body) {
            return Err(
                "Use credential references. Secret fields cannot be sent by this action.".into(),
            );
        }
        // Only the guest can supply a preservation marker. Check all user
        // inputs before adding the version-specific constants.
        match self.op {
            "updateLdapConfiguration" => body["bindingAdminPassword"] = json!(BLANKING_VALUE),
            "setOidcConfiguration" => body["clientSecret"] = json!(OIDC_KEEP),
            "updateSamlConfiguration" => {
                for key in ["signingPrivateKey", "signingCertificate", "metadata"] {
                    body[key] = json!(BLANKING_VALUE);
                }
            }
            _ => {}
        }
        if self.plan["required"] == true || body != json!({}) {
            req.headers
                .push(("content-type".into(), "application/json".into()));
            let bytes = body.to_string().into_bytes();
            if bytes.len() > 2 * 1024 * 1024 {
                return Err("Reduce the request below 2 MiB".into());
            }
            req.body = Some(bytes);
        }
        Ok(req)
    }
}
