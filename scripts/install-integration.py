"""Validate the pinned release and dependencies already supplied by the base."""
import importlib
import importlib.metadata
import json
from pathlib import Path
import zipfile

expected = {"aiofiles": "25.1.0", "jinja2": "3.1.6", "joserfc": "1.7.5"}
destination = Path("/opt/hass-oidc-auth/auth_oidc")
with zipfile.ZipFile("/tmp/auth_oidc.zip") as archive:
    manifest = json.loads(archive.read("manifest.json"))
    assert manifest["domain"] == "auth_oidc"
    assert manifest["version"] == "1.2.1"
    assert set(manifest["requirements"]) == set(expected)
    for name in archive.namelist():
        path = Path(name)
        assert not path.is_absolute() and ".." not in path.parts
    archive.extractall(destination)
assert (destination / "static/style.css").stat().st_size > 0
for package, version in expected.items():
    assert importlib.metadata.version(package) == version, package
    importlib.import_module(package)
