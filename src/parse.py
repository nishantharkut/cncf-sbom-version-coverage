"""Extract package URLs from the downloaded SPDX SBOMs into data/packages.csv."""
import csv, json, pathlib, re, urllib.parse

def split_purl(purl):
    """Return (type, name, version) for a purl. name keeps the namespace, e.g. github.com/a/b."""
    body = purl[4:].split("?", 1)[0].split("#", 1)[0]
    kind, _, rest = body.partition("/")
    name, _, version = rest.rpartition("@") if "@" in rest else (rest, "", "")
    return kind, urllib.parse.unquote(name), urllib.parse.unquote(version)

def main():
    rows, docs = [], []
    chosen = json.load(open("data/chosen.json"))
    for path in sorted(pathlib.Path("data/sboms") / k["key"].replace("/", "__") for k in chosen):
        project = path.name.split("__")[0]
        doc = json.loads(path.read_text())
        creators = ";".join(doc.get("creationInfo", {}).get("creators", []))
        packages = doc.get("packages", [])
        docs.append({"project": project, "file": path.name, "creators": creators, "packages": len(packages)})
        for p in packages:
            for ref in p.get("externalRefs", []):
                if ref.get("referenceType") == "purl":
                    kind, name, version = split_purl(ref["referenceLocator"])
                    rows.append({"project": project, "type": kind, "name": name, "version": version})
    with open("data/packages.csv", "w", newline="") as f:
        w = csv.DictWriter(f, ["project", "type", "name", "version"]); w.writeheader(); w.writerows(rows)
    with open("data/documents.csv", "w", newline="") as f:
        w = csv.DictWriter(f, ["project", "file", "creators", "packages"]); w.writeheader(); w.writerows(docs)
    print(len(docs), "documents,", len(rows), "purl entries")

if __name__ == "__main__":
    main()
