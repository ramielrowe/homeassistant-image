"""Check GHCR package metadata before publishing; fail closed on API errors."""
import json
import os
import urllib.error
import urllib.parse
import urllib.request

owner, repo = os.environ["REPOSITORY"].lower().split("/", 1)
kind = "orgs" if os.environ["OWNER_TYPE"] == "Organization" else "users"
base = f"https://api.github.com/{kind}/{owner}/packages/container/{urllib.parse.quote(repo, safe='')}/versions"
commit_tag = "sha-" + os.environ["GITHUB_SHA"]
version_tag = os.environ["REF_NAME"] if os.environ["REF_TYPE"] == "tag" else None
found = {}
page = 1
while True:
    request = urllib.request.Request(
        f"{base}?per_page=100&page={page}",
        headers={"Authorization": "Bearer " + os.environ["GH_TOKEN"],
                 "Accept": "application/vnd.github+json",
                 "X-GitHub-Api-Version": "2022-11-28"},
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            versions = json.load(response)
    except urllib.error.HTTPError as error:
        if error.code == 404 and page == 1:
            break  # First publication: the package does not exist yet.
        raise RuntimeError(f"Package lookup failed with HTTP {error.code}") from None
    for version in versions:
        for tag in version["metadata"]["container"]["tags"]:
            if tag in (commit_tag, version_tag):
                found[tag] = version["name"]
    if len(versions) < 100:
        break
    page += 1
if version_tag in found and found[version_tag] != found.get(commit_tag):
    raise RuntimeError("Refusing to overwrite an existing version tag")
with open(os.environ["GITHUB_OUTPUT"], "a") as output:
    output.write(f"exists={'true' if commit_tag in found else 'false'}\n")
