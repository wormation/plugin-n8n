use super::*;

fn bounded(n: f64, schema: &Value, min: &str, max: &str) -> bool {
    schema[min].as_f64().is_none_or(|x| n >= x) && schema[max].as_f64().is_none_or(|x| n <= x)
}

fn pattern(value: &str, rule: &str) -> bool {
    let ident = || {
        value
            .bytes()
            .all(|b| b.is_ascii_alphanumeric() || b == b'_')
    };
    let first = value.bytes().next().unwrap_or_default();
    match rule {
        "" => true,
        "^[A-Za-z0-9]{16}$" => {
            value.len() == 16 && value.bytes().all(|b| b.is_ascii_alphanumeric())
        }
        "^[A-Za-z0-9_]+$" => !value.is_empty() && ident(),
        "^[a-zA-Z0-9_-]+$" => {
            !value.is_empty()
                && value
                    .bytes()
                    .all(|b| b.is_ascii_alphanumeric() || b"-_".contains(&b))
        }
        "^[A-Za-z_][A-Za-z0-9_]*$" => (first.is_ascii_alphabetic() || first == b'_') && ident(),
        "^[a-zA-Z][a-zA-Z0-9_]*$" => first.is_ascii_alphabetic() && ident(),
        "^[0-9a-f]{64}$" | "^[0-9a-f]{40}([0-9a-f]{24})?$" => {
            (value.len() == 64 || (rule.contains("40") && value.len() == 40))
                && value
                    .bytes()
                    .all(|b| b.is_ascii_hexdigit() && !b.is_ascii_uppercase())
        }
        r"^[\x21-\x7E]+$" => !value.is_empty() && value.bytes().all(|b| b.is_ascii_graphic()),
        r"^https?:\/\/" | "^https?://" => {
            value.starts_with("https://") || value.starts_with("http://")
        }
        _ => false,
    }
}

pub fn matches(value: &Value, spec: &Value) -> bool {
    if value.is_null() && spec["nullable"] == true {
        return true;
    }
    if spec["enum"]
        .as_array()
        .is_some_and(|items| !items.contains(value))
    {
        return false;
    }
    for mode in ["oneOf", "anyOf", "allOf"] {
        if let Some(options) = spec[mode].as_array() {
            let count = options.iter().filter(|s| matches(value, s)).count();
            if count == 0
                || (mode == "oneOf" && count != 1)
                || (mode == "allOf" && count != options.len())
            {
                return false;
            }
        }
    }
    match text(spec, "type") {
        "object" => value.as_object().is_some_and(|map| {
            let props = &spec["properties"];
            spec["required"].as_array().is_none_or(|keys| {
                keys.iter().all(|key| {
                    let name = key.as_str().unwrap_or("");
                    map.contains_key(name) || props[name]["readOnly"] == true
                })
            }) && map.iter().all(|(k, v)| match props.get(k) {
                Some(s) => s["readOnly"] != true && matches(v, s),
                None => spec["closed"] != true,
            })
        }),
        "array" => value.as_array().is_some_and(|items| {
            bounded(items.len() as f64, spec, "minItems", "maxItems")
                && items.iter().all(|i| matches(i, &spec["items"]))
        }),
        "integer" | "number" => value.as_f64().is_some_and(|n| {
            (spec["type"] == "number" || n.fract() == 0.) && bounded(n, spec, "minimum", "maximum")
        }),
        "boolean" => value.is_boolean(),
        "string" => value.as_str().is_some_and(|s| {
            bounded(s.chars().count() as f64, spec, "minLength", "maxLength")
                && pattern(s, text(spec, "pattern"))
        }),
        "" => true,
        _ => false,
    }
}

pub fn filter(v: &Value) -> bool {
    v.get("type").is_none_or(|m| m == "and" || m == "or")
        && v["filters"].as_array().is_some_and(|a| {
            !a.is_empty()
                && a.iter().all(|item| {
                    let column = text(item, "columnName");
                    column.len() <= 63
                        && pattern(column, "^[a-zA-Z][a-zA-Z0-9_]*$")
                        && item
                            .get("value")
                            .is_some_and(|v| !v.is_array() && !v.is_object())
                        && matches!(
                            text(item, "condition"),
                            "eq" | "neq" | "like" | "ilike" | "gt" | "gte" | "lt" | "lte"
                        )
                })
        })
}

pub fn sensitive(v: &Value) -> bool {
    match v {
        Value::Array(a) => a.iter().any(sensitive),
        Value::Object(m) => m.iter().any(|(key, value)| {
            let key = key.to_ascii_lowercase().replace(['-', '_'], "");
            (matches!(
                key.as_str(),
                "apikey"
                    | "password"
                    | "privatekey"
                    | "clientsecret"
                    | "token"
                    | "authorization"
                    | "accesstoken"
                    | "refreshtoken"
                    | "inviteaccepturl"
                    | "signingprivatekey"
                    | "bindingadminpassword"
                    | "exporterheaders"
                    | "xn8napikey"
                    | "cookie"
                    | "setcookie"
                    | "dsn"
            ) && !value.is_null()
                && value != "")
                || sensitive(value)
        }),
        _ => false,
    }
}
