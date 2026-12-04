#!/bin/bash
# usage: set-worker-limit.sh <nodeName> <transcodegpu limit>; runs on saturn, talks to the tdarr container API.
# Prints CHANGED when it had to adjust the limit.
set -e
NAME="$1"; WANT="$2"
docker exec -i tdarr python3 - "$NAME" "$WANT" <<'PY'
import sys, json, urllib.request
name, want = sys.argv[1], int(sys.argv[2])
base = "http://localhost:8265/api/v2/"
nodes = json.load(urllib.request.urlopen(base + "get-nodes"))
hit = [(k, v) for k, v in nodes.items() if v.get("nodeName") == name]
if not hit:
    print("node %s not registered yet" % name); sys.exit(1)
nid, v = hit[0]
have = v["workerLimits"]["transcodegpu"]
changed = False
for _ in range(abs(want - have)):
    body = json.dumps({"data": {"nodeID": nid, "process": "increase" if want > have else "decrease", "workerType": "transcodegpu"}}).encode()
    urllib.request.urlopen(urllib.request.Request(base + "alter-worker-limit", body, {"content-type": "application/json"})).read()
    changed = True
print("CHANGED" if changed else "ok", name, have, "->", want)
PY
