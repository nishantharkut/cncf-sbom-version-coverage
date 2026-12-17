"""List every object key in a public S3-compatible bucket (anonymous ListObjectsV2)."""
import sys, urllib.request, urllib.parse, xml.etree.ElementTree as ET, json
ENDPOINT = "https://axtwf1hkrwcy.compat.objectstorage.us-sanjose-1.oraclecloud.com"
NS = {"s": "http://s3.amazonaws.com/doc/2006-03-01/"}
def list_keys(bucket):
    token, out = None, []
    while True:
        q = {"list-type": "2", "max-keys": "1000"}
        if token: q["continuation-token"] = token
        with urllib.request.urlopen(f"{ENDPOINT}/{bucket}?{urllib.parse.urlencode(q)}", timeout=60) as r:
            root = ET.fromstring(r.read())
        for c in root.findall("s:Contents", NS):
            out.append({"key": c.find("s:Key", NS).text, "size": int(c.find("s:Size", NS).text),
                        "modified": c.find("s:LastModified", NS).text})
        token = root.findtext("s:NextContinuationToken", namespaces=NS)
        if root.findtext("s:IsTruncated", namespaces=NS) != "true": return out
if __name__ == "__main__":
    keys = list_keys(sys.argv[1])
    json.dump(keys, sys.stdout)
