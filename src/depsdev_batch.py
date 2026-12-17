"""Look every distinct (system, name, version) up with deps.dev versionbatch, the endpoint
BOMHort's license resolver already calls, and record whether it is found and isDefault."""
import csv, json, pathlib, sys, time, urllib.error, urllib.request

SYSTEMS = {"golang": "GO", "npm": "NPM", "maven": "MAVEN", "pypi": "PYPI", "cargo": "CARGO", "nuget": "NUGET"}
URL = "https://api.deps.dev/v3alpha/versionbatch"
BATCH = 5000

def key_for(kind, name, version):
    system = SYSTEMS[kind]
    if system == "MAVEN":
        name = name.replace("/", ":", 1)
    return {"system": system, "name": name, "version": version}

def post(body):
    req = urllib.request.Request(URL, json.dumps(body).encode(), {"Content-Type": "application/json", "User-Agent": "coverage-study"})
    for attempt in range(5):
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code < 500 and e.code != 429:
                raise
        except OSError:
            pass
        time.sleep(5 * 2 ** attempt)
    raise RuntimeError("deps.dev batch kept failing")

def main():
    rows = list(csv.DictReader(open("data/packages.csv")))
    wanted = sorted({(r["type"], r["name"], r["version"]) for r in rows if r["type"] in SYSTEMS and r["version"] and r["name"]})
    print(len(wanted), "distinct versions to look up", file=sys.stderr)
    cache = pathlib.Path("data/depsdev.jsonl")
    done = set()
    if cache.exists():
        done = {tuple(json.loads(l)["key"]) for l in cache.open()}
    todo = [w for w in wanted if w not in done]
    requests_made = 0
    with cache.open("a") as out:
        for start in range(0, len(todo), BATCH):
            chunk = todo[start:start + BATCH]
            reqs = [{"versionKey": key_for(*w)} for w in chunk]
            answered, token = {}, ""
            while True:
                resp = post({"requests": reqs, "pageToken": token} if token else {"requests": reqs})
                requests_made += 1
                for item in resp.get("responses", []):
                    vk = item["request"]["versionKey"]
                    v = item.get("version")
                    answered[(vk["system"], vk["name"], vk["version"])] = {"found": v is not None, "isDefault": bool(v and v.get("isDefault"))}
                token = resp.get("nextPageToken", "")
                if not token:
                    break
                time.sleep(1)
            for w in chunk:
                k = key_for(*w)
                a = answered.get((k["system"], k["name"], k["version"]), {"found": None, "isDefault": None})
                out.write(json.dumps({"key": list(w), **a}) + "\n")
            time.sleep(1)
    print("batch requests made this run:", requests_made, file=sys.stderr)

if __name__ == "__main__":
    main()
