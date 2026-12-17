"""Go major-version blind spot: for each Go module in the corpus, does a newer major
version exist under a /vN module path? deps.dev for the existence probes, the Go module
proxy for the latest version on the module's own path."""
import csv, json, re, sys, time, urllib.error, urllib.parse, urllib.request, concurrent.futures as cf, pathlib

PROXY = "https://proxy.golang.org"
DEPSDEV = "https://api.deps.dev/v3/systems/go/packages/"
CACHE = pathlib.Path("data/cache-goproxy"); CACHE.mkdir(parents=True, exist_ok=True)
MAJOR = re.compile(r"^(?P<base>.+?)/v(?P<n>[2-9]|[1-9][0-9]+)$")

def escape(path):
    return re.sub(r"[A-Z]", lambda m: "!" + m.group().lower(), path)

def fetch(url):
    key = CACHE / (re.sub(r"[^A-Za-z0-9._-]", "_", url.split("://", 1)[1])[:200] + ".json")
    if key.exists():
        return json.loads(key.read_text())
    for attempt in range(4):
        try:
            with urllib.request.urlopen(url, timeout=30) as r:
                result = {"status": r.status, "body": r.read().decode()}
            break
        except urllib.error.HTTPError as e:
            result = {"status": e.code, "body": ""}
            if e.code in (404, 410): break
        except Exception as e:  # network error, retry
            result = {"status": -1, "body": str(e)}
        time.sleep(2 ** attempt)
    key.write_text(json.dumps(result))
    return result

GOPKG = re.compile(r"^(?P<base>gopkg\.in/.+?)\.v(?P<n>[0-9]+)$")
AHEAD = 5  # majors can be skipped (evanphx/json-patch goes from v0 to /v5), so probe several

def probe(module):
    """deps.dev answers from its own index. The Go proxy fetches the origin for paths it has
    never seen, which makes probing thousands of non-existent /vN paths very slow."""
    return DEPSDEV + urllib.parse.quote(module, safe="")

def split_major(module):
    m = GOPKG.match(module)
    if m:
        return m["base"], int(m["n"]), "gopkg"
    m = MAJOR.match(module)
    return (m["base"], int(m["n"]), "path") if m else (module, 1, "path")

def module_for(base, n, style):
    return f"{base}.v{n}" if style == "gopkg" else f"{base}/v{n}"

def newest_major(base, current, style):
    """Highest major N in current+1..current+AHEAD with at least one tagged version."""
    found = None
    for n in range(current + 1, current + AHEAD + 1):
        r = fetch(probe(module_for(base, n, style)))
        # count only a clean release vN.x.y, not pseudo-versions or pre-releases
        if r["status"] == 200 and re.search(r'"version":\s*"v%d\.\d+\.\d+"' % n, r["body"]):
            found = n
    return found

def latest_same_path(module):
    r = fetch(f"{PROXY}/{escape(module)}/@latest")
    return json.loads(r["body"]) if r["status"] == 200 else None

def check(module):
    base, current, style = split_major(module)
    newer = newest_major(base, current, style)
    latest = latest_same_path(module)
    return {"module": module, "status": "ok", "path_major": current, "newer_major": newer or "",
            "latest_same_path": (latest or {}).get("Version", ""), "latest_time": (latest or {}).get("Time", "")}

def urls_for(module):
    base, current, style = split_major(module)
    probes = [probe(module_for(base, n, style)) for n in range(current + 1, current + AHEAD + 1)]
    return probes + [f"{PROXY}/{escape(module)}/@latest"]

def main():
    modules = sorted({r["name"] for r in csv.DictReader(open("data/packages.csv")) if r["type"] == "golang" and r["name"] and r["name"] != "stdlib"})
    print(len(modules), "distinct Go modules", file=sys.stderr)
    urls = sorted({u for m in modules for u in urls_for(m)})
    print(len(urls), "proxy URLs", file=sys.stderr)
    with cf.ThreadPoolExecutor(48) as ex:  # fill the cache in parallel, check() then reads it
        list(ex.map(fetch, urls))
    results = [check(m) for m in modules]
    with open("data/gomajor.csv", "w", newline="") as f:
        w = csv.DictWriter(f, ["module", "status", "path_major", "newer_major", "latest_same_path", "latest_time"])
        w.writeheader(); w.writerows(results)

if __name__ == "__main__":
    main()
