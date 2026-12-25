"""Verify that the CLI packed the locally tested guest and its approved manifest."""

import base64
import hashlib
import json
import subprocess
import sys
import tomllib
from pathlib import Path
from xml.etree import ElementTree

bundle = Path(sys.argv[1]).read_bytes()
digest = hashlib.sha256(bundle).hexdigest()
if len(sys.argv) > 2 and digest != sys.argv[2]:
    raise SystemExit("Package digest mismatch")
packed = json.loads(bundle)
guest = base64.b64decode(packed["component"], validate=True)
assert guest == Path("plugin.wasm").read_bytes()
manifest = tomllib.loads(Path("manifest.toml").read_text())
# The CLI embeds sanitized SVG markup, sorting attributes and removing whitespace.
assert manifest["icon"] == "plugin:route"
icons = manifest.pop("icons")
assert icons.keys() == packed["manifest"]["icons"].keys() == {"route"}
for name, path in icons.items():
    source = ElementTree.canonicalize(from_file=path, strip_text=True)
    embedded = ElementTree.canonicalize(
        packed["manifest"]["icons"][name], strip_text=True
    )
    assert source == embedded, name
# The CLI canonicalizes these two sets before it serializes the manifest.
manifest["kinds"].sort()
for policy in manifest["execution"].values():
    policy["requires"].sort()
for key, value in manifest.items():
    assert packed["manifest"][key] == value, key
assert not packed["manifest"].get("http_credential")
subprocess.run(["wasm-tools", "validate", "plugin.wasm"], check=True)
wit = subprocess.check_output(
    ["wasm-tools", "component", "wit", "plugin.wasm"], text=True
)
for interface in (
    "import wormation:node/host@0.3.0;",
    "export wormation:node/node@0.3.0;",
):
    assert interface in wit
print("Bundle SHA-256:", digest)
print("Component SHA-256:", hashlib.sha256(guest).hexdigest())
