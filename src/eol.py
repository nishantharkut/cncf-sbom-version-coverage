"""Match SBOM package URLs to endoflife.date products and cycles. Offline, standard library only.

Usage: python src/eol.py DATA_FOLDER
Rules: a product is matched only through the package URL identifiers endoflife.date publishes, plus the small
distro map below. A version with no listed cycle is reported as not evaluated with a reason, never as supported.
"""
import collections as C
import csv
import json
import re
import sys
from pathlib import Path
from urllib.parse import parse_qs, unquote

DISTRO = {  # SBOM distro id -> endoflife.date product
    "debian": "debian", "ubuntu": "ubuntu", "alpine": "alpine-linux", "centos": "centos", "fedora": "fedora",
    "rocky": "rocky-linux", "almalinux": "almalinux", "amzn": "amazon-linux", "rhel": "rhel",
}
OS_TYPES = ("deb", "apk", "rpm")


def numbers(version):
    """Leading numeric parts of a version: v1.8.1-rc1 -> [1, 8, 1]. Drops an epoch such as 1:2.3."""
    version = re.sub(r"^\d+:", "", version or "")
    m = re.match(r"v?(\d+(?:\.\d+)*)", version)
    return [int(x) for x in m.group(1).split(".")] if m else []


def cycle(product, version):
    """The most specific release whose name is a numeric prefix of the version, or None."""
    v, best = numbers(version), None
    for r in product["releases"]:
        n = numbers(r["name"]) if re.fullmatch(r"\d+(\.\d+)*", r["name"]) else []
        if n and v[: len(n)] == n and (best is None or len(n) > len(numbers(best["name"]))):
            best = r
    return best


def status(product, version):
    if not numbers(version):
        return "no usable version", None
    r = cycle(product, version)
    if r is None:
        return "no matching cycle", None
    return ("eol" if r["isEol"] else "supported"), r


def load(raw):
    products = {p["name"]: p for p in json.loads((raw / "products-full.json").read_text())["result"]}
    ids = {}
    for i in json.loads((raw / "purl.json").read_text())["result"]:
        ids.setdefault(unquote(i["identifier"].split("?")[0]).lower(), i["product"]["name"])
    return products, ids


def parse(purl):
    body, _, query = purl.partition("?")
    name, _, version = body.rpartition("@") if "@" in body.split("/")[-1] else (body, "", "")
    return unquote(name).lower(), unquote(version), parse_qs(query)


def corpus(raw, products, ids):
    rows = list(csv.DictReader((raw.parent / "packages.csv").open()))
    names = {}
    for p in products.values():
        for n in [p["name"], *p["aliases"]]:
            names.setdefault(n.lower(), p["name"])
    got, by_product, projects, naive = C.Counter(), C.defaultdict(C.Counter), C.defaultdict(set), C.Counter()
    for r in rows:
        key = f"pkg:{r['type']}/{r['name']}".lower()
        if key in ids:
            s, _ = status(products[ids[key]], r["version"])
            got[s] += 1
            by_product[ids[key]][s] += 1
            if s == "eol":
                projects[ids[key]].add(r["project"])
        else:
            last = re.sub(r"^v\d+$", "", r["name"].split("/")[-1].lower()) or r["name"].split("/")[-2].lower()
            if last in names:
                naive[(key, names[last])] += 1
    total = len({r["project"] for r in rows})
    allp = set().union(*projects.values())
    rest = set().union(*(v for k, v in projects.items() if k != "gorilla"))
    print(f"CNCF CORPUS: {len(rows)} package URL entries, {total} projects with package URLs")
    print(f"  matched through a published identifier: {sum(got.values())} ({100 * sum(got.values()) / len(rows):.1f}%), {len(by_product)} products")
    print("  status:", dict(got.most_common()))
    print(f"  projects with at least one entry past end of life: {len(allp)} of {total}; without gorilla: {len(rest)}")
    for p, c in sorted(by_product.items(), key=lambda x: -sum(x[1].values())):
        print(f"    {p:40} {dict(c)}  projects flagged {len(projects[p])}")
    print(f"  matching by product name instead would add {sum(naive.values())} entries, {len(naive)} distinct packages, for example:")
    for (k, p), n in naive.most_common(12):
        print(f"    {n:4}  {k} -> {p}")


def images(folder, products, ids):
    print("\nIMAGES: status of the distro and of runtimes found by identifier; distro packages judged by their upstream cycle are shown apart")
    tot = C.Counter()
    for f in sorted(folder.glob("*.cdx.json")):
        comps = json.loads(f.read_text())["components"]
        purls = [parse(c["purl"]) for c in comps if c.get("purl")]
        d = C.Counter(q["distro"][0] for _, _, q in purls if "distro" in q)
        name, _, ver = d.most_common(1)[0][0].rpartition("-") if d else ("", "", "")
        s, r = status(products[DISTRO[name]], ver) if name in DISTRO else ("distro not mapped", None)
        out, up = [], C.Counter()
        bad = set()
        for k, v, _ in sorted({(k, v, "") for k, v, _ in purls}):
            if k not in ids:
                continue
            st, cy = status(products[ids[k]], v)
            if k.split(":")[1].split("/")[0] in OS_TYPES:
                up[st] += 1
                if st == "eol":
                    bad.add(f"{k.split('/')[-1]} {v}")
            else:
                out.append(f"{ids[k]} {v}: {st}")
        if s == "supported":
            tot["supported images"] += 1
            tot["with a distro package past upstream end of life"] += bool(bad)
            tot["such packages"] += len(bad)
        print(f"  {f.name[:-9]:22} distro {name} {ver}: {s}{' since ' + r['eolFrom'] if r and r['isEol'] and r['eolFrom'] else ''} | {'; '.join(out) or 'no runtime found'} | distro packages by upstream cycle: {dict(up)} {sorted(bad)[:6]}")
    print("  on images whose distro is supported:", dict(tot))


if __name__ == "__main__":
    raw = Path(sys.argv[1]) / "eol"
    sboms = raw / "images"
    products, ids = load(raw)
    print("endoflife.date:", len(products), "products,", len(ids), "package URL identifiers, generated", json.loads((raw / "products-full.json").read_text())["generated_at"][:10])
    corpus(raw, products, ids)
    images(sboms, products, ids)
