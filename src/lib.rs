//! n8n Public API guest. Only the worker knows the selected API key.
use serde_json::{Value, json};
use wormation_plugin_sdk::guest_v3::{
    self, Capability, Context, Descriptor, NodeError, NodeResult, Outcome, OutputItem, Source,
    exports::wormation::node::node::Guest, host, wormation::node::types::ItemError,
};

mod request;
mod response;
mod validate;
include!(concat!(env!("OUT_DIR"), "/catalog.rs"));

// n8n@3.7.6, packages/workflow/src/constants.ts: CREDENTIAL_BLANKING_VALUE.
// The LDAP service and SAML mapper recognize the same marker.
const BLANKING_VALUE: &str = "__n8n_BLANK_VALUE_e5362baf-c777-4d57-a609-6eaf1f9e87f6";
// packages/cli/src/modules/sso-oidc/constants.ts: OIDC_CLIENT_SECRET_REDACTED_VALUE.
const OIDC_KEEP: &str = "__n8n_CLIENT_SECRET_VALUE_e5362baf-c777-4d57-a609-6eaf1f9e87f6";

struct N8n;
type Result<T> = std::result::Result<T, String>;

fn flag(config: &Value, name: &str) -> Result<bool> {
    match config.get(name) {
        None => Ok(false),
        Some(Value::Bool(v)) => Ok(*v),
        _ => Err(format!("{name} must be a boolean")),
    }
}

fn text<'a>(object: &'a Value, name: &str) -> &'a str {
    object[name].as_str().unwrap_or_default()
}

struct Action<'a> {
    op: &'a str,
    plan: Value,
    base: &'a str,
    config: &'a Value,
    pages: u64,
    raw: bool,
    keep: bool,
}

impl<'a> Action<'a> {
    fn new(kind: &str, config: &'a Value, total: u32) -> Result<Self> {
        let op = config
            .get("operation")
            .map_or("getWorkflows", |v| v.as_str().unwrap_or(""));
        let resource = config
            .get("resource")
            .map_or("workflow", |v| v.as_str().unwrap_or(""));
        let spec = plan_json(op).ok_or("Choose a supported n8n operation")?;
        let plan: Value = serde_json::from_str(spec).map_err(|_| "Invalid operation catalog")?;
        if plan["kind"] != kind || plan["resource"] != resource {
            return Err("Choose a valid operation for this resource".into());
        }
        let credential = &config["credential"];
        let url = text(credential, "url");
        let base = url.strip_suffix('/').unwrap_or(url);
        let origin = text(credential, "origin");
        let valid = origin.strip_prefix("https://").is_some_and(|s| {
            !s.is_empty()
                && s.bytes()
                    .all(|b| b.is_ascii_alphanumeric() || b"-.:[]".contains(&b))
        }) && base.strip_prefix(origin).is_some_and(|path| {
            path.starts_with('/')
                && path[1..].split('/').all(|segment| {
                    !matches!(segment, "" | "." | "..")
                        && segment
                            .bytes()
                            .all(|c| c.is_ascii_alphanumeric() || b"-._~".contains(&c))
                })
        });
        if !valid {
            return Err(
                "Select an n8n API credential with its full HTTPS base URL including /api/v1"
                    .into(),
            );
        }
        let forbidden: &[&str] = match op {
            "createCredential" | "updateCredential" => &["data", "type", "isPartialData", "apiKey"],
            "createPromotionProvider" | "updatePromotionProvider" => &["auth", "password", "token"],
            "setOidcConfiguration" => &["clientSecret"],
            "updateLdapConfiguration" => &["bindingAdminPassword", "allowUnauthorizedCerts"],
            "updateSamlConfiguration" => &["signingPrivateKey", "signingCertificate", "metadata"],
            "updateOtelSettings" | "testOtelTrace" => &["exporterHeaders"],
            "createLogStreamingDestination" | "updateLogStreamingDestination" => {
                &["type", "dsn", "jsonHeaders", "headerParameters"]
            }
            _ => &[],
        };
        if forbidden
            .iter()
            .any(|key| config.get(key).is_some() || config["$expressions"].get(key).is_some())
        {
            return Err("Unsupported sensitive configuration. Manage secrets in n8n.".into());
        }
        if let Some(key) = plan["confirm"].as_str()
            && !flag(config, key)?
        {
            return Err(format!(
                "Confirm {op} after reviewing the target and impact"
            ));
        }
        if op == "updateLdapConfiguration" && total > 1 {
            return Err("Replace LDAP settings with one reviewed input at a time".into());
        }
        let pages = if plan["paging"].is_string() {
            config
                .get("pages")
                .map_or(Some(1), Value::as_u64)
                .filter(|n| (1..=10).contains(n))
                .ok_or("Maximum pages must be 1–10")?
        } else {
            1
        };
        if pages * u64::from(total) > 1024 {
            return Err("Reduce input items or pages to at most 1,024 requests".into());
        }
        if total > 1
            && plan["inputs"]
                .as_array()
                .unwrap()
                .iter()
                .any(|i| i["location"] == "header")
        {
            let key = text(config, "idempotencyKey");
            if !key.is_empty() && !key.contains("{{") {
                return Err("Map a unique idempotency key for each input".into());
            }
        }
        let raw = plan["raw"] == true && flag(config, "useRawData")?;
        let keep = plan["list"] == true && flag(config, "keepPage")?;
        Ok(Self {
            op,
            plan,
            base,
            config,
            pages,
            raw,
            keep,
        })
    }

    fn render(&self, key: &str, source: &Source) -> Result<Value> {
        let rendered =
            host::render(key, source).map_err(|_| format!("Check {key} and its expression"))?;
        serde_json::from_str(&rendered).map_err(|_| format!("Invalid mapped value for {key}"))
    }
}

impl Guest for N8n {
    fn descriptors() -> Vec<Descriptor> {
        FORMS
            .iter()
            .map(|&(kind, label, schema)| Descriptor {
                kind: kind.into(),
                display_name: label.into(),
                category: "Integrations".into(),
                description: if kind == "n8n.api" {
                    "Manage workflows, executions, evaluations and tags in n8n.".into()
                } else {
                    format!(
                        "Manage {} on the selected n8n instance.",
                        &label["n8n · ".len()..]
                    )
                },
                icon: "plugin:route".into(),
                inputs: vec!["main".into()],
                outputs: vec!["main".into()],
                dynamic_outputs: false,
                config_schema: schema.into(),
                automatic_retry: false,
                requires: vec![Capability::Batch, Capability::Expressions, Capability::Http],
            })
            .collect()
    }

    fn output_ports(_: String, _: String) -> Vec<String> {
        vec!["main".into()]
    }

    fn execute(kind: String, context: Context) -> std::result::Result<NodeResult, NodeError> {
        let config: Value = serde_json::from_str(&context.config)
            .map_err(|_| NodeError::Config("Invalid n8n configuration".into()))?;
        let inputs: Vec<serde::de::IgnoredAny> = context
            .inputs
            .iter()
            .find(|i| i.port == "main")
            .map(|i| serde_json::from_str(&i.items))
            .transpose()
            .map_err(|_| NodeError::Execution("Invalid input items".into()))?
            .unwrap_or_default();
        let (offset, total) = context
            .batch
            .as_ref()
            .map_or((0, inputs.len() as u32), |b| (b.offset, b.total));
        let action = Action::new(&kind, &config, total).map_err(NodeError::Config)?;
        let mut outcomes = Vec::new();
        for index in 0..inputs.len() as u32 {
            let origin = Source {
                port: "main".into(),
                index: offset + index,
            };
            match action.run(&origin) {
                Ok(items) => outcomes.extend(items.into_iter().map(|item| {
                    Outcome::Item(OutputItem {
                        port: "main".into(),
                        item,
                        origin: Some(origin.clone()),
                    })
                })),
                Err(e) => {
                    let message = format!("n8n {}: {e}", action.op);
                    if !context.collect_item_errors {
                        return Err(NodeError::Execution(message));
                    }
                    outcomes.push(Outcome::Failure(ItemError { origin, message }));
                }
            }
        }
        Ok(NodeResult::Output(outcomes))
    }
}

guest_v3::export_v3!(N8n with_types_in guest_v3);

#[cfg(test)]
mod tests {
    use super::*;
    use wormation_plugin_sdk::forms;

    #[test]
    fn validate_exported_forms() {
        let mut ids = std::collections::BTreeSet::new();
        for descriptor in N8n::descriptors() {
            assert_eq!(descriptor.icon, "plugin:route");
            let kind = descriptor.kind.as_str();
            let schema = &descriptor.config_schema;
            let mut form: Value = serde_json::from_str(schema).unwrap();
            let routes = form
                .as_object_mut()
                .unwrap()
                .remove("lookups")
                .unwrap_or(json!({}));
            form = forms::schema(form).unwrap_or_else(|e| panic!("{kind}: {e}"));
            for (key, route) in routes.as_object().unwrap() {
                form = forms::with_lookup(form, key, route.clone())
                    .unwrap_or_else(|e| panic!("{kind} {key}: {e}"));
            }
            for option in form["fields"][1]["options"].as_array().unwrap() {
                let id = text(option, "value");
                assert!(ids.insert(id.to_owned()));
                let plan: Value = serde_json::from_str(plan_json(id).unwrap()).unwrap();
                assert_eq!(plan["kind"], kind);
                assert_eq!(plan["resource"], option["parents"][0]);
            }
        }
        assert_eq!(ids.len(), 221);
    }
}
