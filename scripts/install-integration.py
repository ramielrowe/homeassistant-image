"""Validate the pinned release and dependencies already supplied by the base."""
import importlib
import importlib.metadata
import json
from pathlib import Path
import zipfile

expected = {"aiofiles": "25.1.0", "jinja2": "3.1.6", "joserfc": "1.8.0"}
components = [
    ("auth_oidc", "1.2.1", "/opt/hass-oidc-auth/auth_oidc", set(expected)),
    ("hacs", "2.0.5", "/opt/hacs/hacs", {"aiogithubapi>=22.10.1"}),
]
for domain, version, destination, requirements in components:
    with zipfile.ZipFile(f"/tmp/{domain}.zip") as archive:
        manifest = json.loads(archive.read("manifest.json"))
        assert manifest["domain"] == domain
        assert manifest["version"] == version
        assert set(manifest["requirements"]) == requirements
        for name in archive.namelist():
            path = Path(name)
            assert not path.is_absolute() and ".." not in path.parts
        archive.extractall(destination)
assert Path("/opt/hass-oidc-auth/auth_oidc/static/style.css").stat().st_size > 0
assert any(Path("/opt/hacs/hacs/hacs_frontend").rglob("*.js"))
expected["aiogithubapi"] = "26.0.0"
for package, version in expected.items():
    assert importlib.metadata.version(package) == version, package
    importlib.import_module(package)
