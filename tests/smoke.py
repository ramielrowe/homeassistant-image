"""Exercise the real /init hook with a persistent Docker volume and a restart."""
import subprocess
import sys
import time
import uuid

image = sys.argv[1]
platform = sys.argv[2] if len(sys.argv) > 2 else "linux/arm64"
name = "ha-oidc-test-" + uuid.uuid4().hex[:12]
volume = name + "-config"


def docker(*args):
    try:
        return subprocess.check_output(["docker", *args], text=True, stderr=subprocess.STDOUT).strip()
    except subprocess.CalledProcessError as error:
        raise RuntimeError(error.output) from error


def wait_for_hook():
    for _ in range(90):
        if "Installed image-managed auth_oidc and hacs" in docker("logs", name):
            return
        if docker("inspect", "-f", "{{.State.Running}}", name) != "true":
            raise RuntimeError(docker("logs", name))
        time.sleep(1)
    raise RuntimeError("Initialization hook did not complete")


try:
    docker("volume", "create", volume)
    docker("run", "-d", "--platform", platform, "--name", name,
           "-v", volume + ":/config", image)
    wait_for_hook()
    docker("exec", name, "python3", "-c", """
import json, pathlib, importlib.metadata
p = pathlib.Path('/config/custom_components/auth_oidc')
assert json.loads((p / 'manifest.json').read_text())['version'] == '1.2.1'
assert (p / 'static/style.css').stat().st_size > 0
import aiofiles, jinja2, joserfc
import sys
sys.path.insert(0, '/config')
import homeassistant.components.http
import custom_components.auth_oidc
import custom_components.auth_oidc.provider
import custom_components.auth_oidc.tools.oidc_client
h = pathlib.Path('/config/custom_components/hacs')
assert json.loads((h / 'manifest.json').read_text())['version'] == '2.0.5'
assert any((h / 'hacs_frontend').rglob('*.js'))
assert importlib.metadata.version('aiogithubapi') == '26.0.0'
import custom_components.hacs
import custom_components.hacs.config_flow
storage = pathlib.Path('/config/.storage')
storage.mkdir(exist_ok=True)
(storage / 'hacs.test-preserve').write_text('hacs settings')
pathlib.Path('/config/www/community/example').mkdir(parents=True)
(h / 'obsolete.py').write_text('old')
pathlib.Path('/config/keep.txt').write_text('persistent')
pathlib.Path('/config/custom_components/other').mkdir()
(p / 'obsolete.py').write_text('old')
""")
    docker("stop", "-t", "10", name)
    docker("rm", name)
    docker("run", "-d", "--platform", platform, "--name", name,
           "-v", volume + ":/config", image)
    wait_for_hook()
    docker("exec", name, "python3", "-c", """
from pathlib import Path
assert Path('/config/keep.txt').read_text() == 'persistent'
assert Path('/config/custom_components/other').is_dir()
assert not Path('/config/custom_components/auth_oidc/obsolete.py').exists()
assert not Path('/config/custom_components/hacs/obsolete.py').exists()
assert Path('/config/.storage/hacs.test-preserve').read_text() == 'hacs settings'
assert Path('/config/www/community/example').is_dir()
""")
    print(f"PASS: {platform}: /init, volume installation, restart, stale-file cleanup")
finally:
    subprocess.run(["docker", "rm", "-f", name], stdout=subprocess.DEVNULL)
    subprocess.run(["docker", "volume", "rm", volume], stdout=subprocess.DEVNULL)
