"""Build the ICX switch model from the patch-panel layout (pure data, no I/O)."""
from ansible.errors import AnsibleFilterError


def icx_model(panels, profiles, vlans, uplinks, stack="1/1"):
    """panels: {PP1: [{l,p}...], PP2: [...]} ; PP1 -> odd ports, PP2 -> even.
    Returns {ports:[...], vlans:{id:{tagged:[],untagged:[]}}}"""
    parity = {"PP1": 1, "PP2": 0}
    ports = []
    for pp, items in panels.items():
        if pp not in parity:
            raise AnsibleFilterError("unknown panel %s (expected PP1/PP2)" % pp)
        if len(items) != 24:
            raise AnsibleFilterError("%s has %d entries, expected 24" % (pp, len(items)))
        for i, it in enumerate(items, 1):
            n = 2 * i - 1 if parity[pp] else 2 * i
            ports.append(dict(iface="%s/%d" % (stack, n), n=n, pp="%s-%02d" % (pp, i),
                              label=it.get("l", ""), profile=it["p"]))
    for u in uplinks:
        ports.append(dict(iface=u["iface"], n=1000, pp="UPLINK", label=u["label"],
                          profile=u["profile"]))
    members = {v: dict(tagged=[], untagged=[]) for v in vlans}
    out = []
    seen = set()
    for p in sorted(ports, key=lambda x: (x["n"], x["iface"])):
        if p["iface"] in seen:
            raise AnsibleFilterError("duplicate port %s" % p["iface"])
        seen.add(p["iface"])
        prof = profiles.get(p["profile"])
        if prof is None:
            raise AnsibleFilterError("%s: unknown profile %s" % (p["pp"], p["profile"]))
        p["disabled"] = bool(prof.get("disabled"))
        native = prof.get("native")
        tags = prof.get("tagged", [])
        p["native"], p["tagged"] = native, tags
        p["poe"] = prof.get("poe", True)
        p["edge"] = prof.get("edge", False)
        for v in ([native] if native else []) + tags:
            if v not in vlans:
                raise AnsibleFilterError("%s: VLAN %s not defined" % (p["pp"], v))
        if p["disabled"]:
            out.append(p)
            continue
        if tags:                      # trunk: native VLAN is dual-mode, member of every VLAN tagged
            for v in sorted(set(tags) | {native}):
                members[v]["tagged"].append(p["iface"])
        elif native:
            members[native]["untagged"].append(p["iface"])
        out.append(p)
    return dict(ports=out, vlans=members)


def icx_ports(ifaces, per_line=8):
    """['1/1/1','1/1/2'] -> ['ethe 1/1/1 ethe 1/1/2', ...] chunked for CLI line length."""
    chunks = [ifaces[i:i + per_line] for i in range(0, len(ifaces), per_line)]
    return ["ethe " + " ethe ".join(c) for c in chunks]


class FilterModule(object):
    def filters(self):
        return {"icx_model": icx_model, "icx_ports": icx_ports}
