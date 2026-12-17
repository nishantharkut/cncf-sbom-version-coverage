"""Pick the newest release SBOM per CNCF project and download it."""
import json, re, sys, urllib.request, concurrent.futures as cf, pathlib
from list_keys import ENDPOINT
def vkey(v):
    return tuple(int(p) if p.isdigit() else -1 for p in re.split(r"[.\-+]", v.lstrip("v")))
# project/version/file only. 15 keys are sub-module SBOMs (kpt/porch/v0.0.30/..., containerd/api/...)
keys = [k for k in json.load(open("data/keys-project.json"))
        if k["key"].endswith("_spdx.json") and not k["key"].startswith("_") and len(k["key"].split("/")) == 3]
newest = {}
for k in keys:
    project, version = k["key"].split("/")[:2]
    if project not in newest or vkey(version) > vkey(newest[project]["key"].split("/")[1]):
        newest[project] = k
chosen = sorted(newest.values(), key=lambda k: k["key"])
json.dump(chosen, open("data/chosen.json", "w"), indent=1)
print(len(chosen), "projects,", round(sum(k["size"] for k in chosen) / 1e6), "MB")
out = pathlib.Path("data/sboms"); out.mkdir(exist_ok=True)
def get(k):
    p = out / k["key"].replace("/", "__")
    if not p.exists():
        with urllib.request.urlopen(f"{ENDPOINT}/cncf-project-sboms/{k['key']}", timeout=120) as r:
            p.write_bytes(r.read())
    return p
with cf.ThreadPoolExecutor(6) as ex:
    done = list(ex.map(get, chosen))
print(len(done), "downloaded")
