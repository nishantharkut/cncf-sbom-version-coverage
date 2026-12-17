"""Turn data/*.csv and data/depsdev.jsonl into the numbers used in REPORT.md."""
import csv, collections, json, math, re, statistics
from datetime import datetime, timezone

PSEUDO = re.compile(r"(?:^|[.-])(?:0\.)?(\d{14})-[0-9a-f]{12}(?:\+incompatible)?$")
SEMVER = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)")

def major_of(version):
    m = SEMVER.match(version)
    return int(m[1]) if m else None

def pct(a, b):
    return f"{a:,} of {b:,} ({100 * a / b:.1f}%)" if b else f"{a} of 0"

def main():
    docs = list(csv.DictReader(open("data/documents.csv")))
    rows = list(csv.DictReader(open("data/packages.csv")))
    print("CORPUS")
    print(f"  SBOMs: {len(docs)} (newest release per CNCF project in cncf-project-sboms)")
    gen = collections.Counter()
    for d in docs:
        tool = next((c.split("Tool: ")[1] for c in d["creators"].split(";") if c.startswith("Tool: ") and ("waybill" in c or "bom-" in c or "mikebom" in c)), "other")
        gen[re.sub(r"[-_ ]?v?\d.*$", "", tool)] += 1
    print("  generators:", dict(gen.most_common()))
    print(f"  SBOMs with no package URL: {sum(1 for d in docs if not any(r['project'] == d['project'] for r in rows))}")
    print(f"  purl entries: {len(rows):,}, by type: {dict(collections.Counter(r['type'] for r in rows).most_common())}")
    print(f"  entries without a version: {pct(sum(1 for r in rows if not r['version']), len(rows))}")

    print("\nGO MAJOR-VERSION BLIND SPOT")
    go = [r for r in rows if r["type"] == "golang" and r["name"] and r["name"] != "stdlib"]
    gm = {r["module"]: r for r in csv.DictReader(open("data/gomajor.csv"))}
    mods = sorted({r["name"] for r in go})
    newer = {m for m in mods if gm.get(m, {}).get("newer_major")}
    print(f"  distinct Go modules: {len(mods):,}")
    print(f"  with a newer major under a /vN (or gopkg.in .vN) path: {pct(len(newer), len(mods))}")
    entries_newer = [r for r in go if r["name"] in newer]
    print(f"  Go entries on such a module: {pct(len(entries_newer), len(go))}")
    print(f"  SBOMs with at least one: {pct(len({r['project'] for r in entries_newer}), len({r['project'] for r in go}))}")
    # pseudo-versions have no clean distance and count as unknown, as #509 proposes
    behind_same = behind_any = unknown = 0
    for r in go:
        info = gm.get(r["name"], {})
        installed = None if PSEUDO.search(r["version"]) else major_of(r["version"])
        latest = info.get("latest_same_path", "")
        latest_major = None if PSEUDO.search(latest) else major_of(latest)
        if installed is None:
            unknown += 1
            continue
        same = latest_major is not None and latest_major > installed
        other = bool(info.get("newer_major")) and int(info["newer_major"]) > installed
        behind_same += same
        behind_any += same or other
    known = len(go) - unknown
    print(f"  Go entries with a clean installed version: {known:,} (unknown, pseudo or unparsable: {unknown:,})")
    print(f"  of those, a major behind on the same path only: {pct(behind_same, known)}")
    print(f"  of those, a major behind on the same path or through a newer /vN path: {pct(behind_any, known)}")
    skips = collections.Counter(min(5, int(gm[m]["newer_major"]) - int(gm[m]["path_major"])) for m in newer)
    print(f"  newest major found minus path major (5 = the probe limit of five): {dict(sorted(skips.items()))}")
    projects = collections.defaultdict(set)
    for r in entries_newer:
        projects[r["name"]].add(r["project"])
    top = sorted(projects.items(), key=lambda kv: -len(kv[1]))[:8]
    print("  most common:", ", ".join(f"{m} (latest on own path {gm[m]['latest_same_path']}, newer major v{gm[m]['newer_major']}, {len(p)} SBOMs)" for m, p in top))

    print("\nGO PSEUDO-VERSIONS")
    pseudo = [r for r in go if PSEUDO.search(r["version"])]
    print(f"  Go entries on a pseudo-version: {pct(len(pseudo), len(go))}")
    ages, untagged = [], 0
    for r in pseudo:
        info = gm.get(r["name"], {})
        if PSEUDO.search(info.get("latest_same_path", "")):
            untagged += 1
        if info.get("latest_time") and not PSEUDO.search(info.get("latest_same_path", "")):
            t = datetime.strptime(PSEUDO.search(r["version"])[1], "%Y%m%d%H%M%S").replace(tzinfo=timezone.utc)
            latest = datetime.fromisoformat(info["latest_time"].replace("Z", "+00:00"))
            ages.append((latest - t).days)
    print(f"  of those, on modules whose @latest on the proxy is itself a pseudo-version (no tagged release on that path): {pct(untagged, len(pseudo))}")
    if ages:
        print(f"  where the module has a tagged release ({len(ages):,} entries): the pseudo-version commit is newer than the latest tag in {pct(sum(a < 0 for a in ages), len(ages))}, and over a year older in {pct(sum(a > 365 for a in ages), len(ages))}")

    print("\nDEPS.DEV VERSIONBATCH (request budget for a refresh)")
    present = {(r["type"], r["name"], r["version"]) for r in rows}
    dd = [d for d in (json.loads(l) for l in open("data/depsdev.jsonl")) if tuple(d["key"]) in present]
    by = collections.defaultdict(list)
    for d in dd:
        by[d["key"][0]].append(d)
    total_entries = sum(1 for r in rows if r["type"] in by and r["version"])
    print(f"  entries with a version in deps.dev ecosystems: {total_entries:,}, distinct versions: {len(dd):,}")
    for eco, items in sorted(by.items(), key=lambda kv: -len(kv[1])):
        found = [d for d in items if d["found"]]
        default = [d for d in found if d["isDefault"]]
        need_pkg = {d["key"][1] for d in found if not d["isDefault"]}
        print(f"  {eco}: {len(items):,} versions, found {pct(len(found), len(items))}, already default {pct(len(default), len(found))}, packages needing GetPackage {len(need_pkg):,} of {len({d['key'][1] for d in found}):,}")
    found = [d for d in dd if d["found"]]
    need_pkg = {(d["key"][0], d["key"][1]) for d in found if not d["isDefault"]}
    all_pkg = {(d["key"][0], d["key"][1]) for d in found}
    # deps.dev answers versionbatch 100 versions per page (checked: 1,000 requested, 10 pages of 100),
    # and the request body is re-sent with each page token. BOMHort sends up to 5,000 per batch.
    pages = sum(math.ceil(min(5000, len(dd) - i) / 100) for i in range(0, len(dd), 5000))
    sample = [{"versionKey": {"system": "GO", "name": d["key"][1], "version": d["key"][2]}} for d in dd[:5000]]
    body_kb = len(json.dumps({"requests": sample})) / 1024
    print(f"  versionbatch pages for {len(dd):,} versions: {pages} POSTs, each re-sending up to 5,000 keys (about {body_kb:,.0f} KB for a full batch)")
    print(f"  at BOMHort's deps.dev limit of 2 requests a second: about {pages / 2 / 60:.1f} minutes for the batch pages")
    print(f"  then GetPackage only for packages whose version is not the default: {len(need_pkg):,} more requests (about {len(need_pkg) / 2 / 60:.0f} minutes at 2/s), against {len(all_pkg):,} if every package is fetched")
    print(f"  not found: {pct(len(dd) - len(found), len(dd))}")

if __name__ == "__main__":
    main()
