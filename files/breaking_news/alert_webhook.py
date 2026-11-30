#!/usr/bin/env python3
"""Alertmanager webhook -> Pushover with per-service logo. Listens on :9095, accepts only saturn (10.20.0.2)."""
import html, json, sys, os
from http.server import BaseHTTPRequestHandler, HTTPServer
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pushover_send import send, icon_for

ALLOWED = {"10.20.0.2", "127.0.0.1"}
BY_ALERT = {  # alertname prefix -> logo slug
    "Borg": "borg", "BackupMetrics": "borg", "GuestBackup": "proxmox", "PveConfig": "proxmox",
    "Vzdump": "proxmox", "SaturnRootDisk": "openmediavault", "WanUnreachable": "opnsense",
    "TlsCert": "nginx-proxy-manager", "BlackboxProbes": "prometheus",
}


def logo(alert):
    l, a = alert.get("labels", {}), alert.get("annotations", {})
    for k, v in BY_ALERT.items():
        if l.get("alertname", "").startswith(k):
            return v
    return icon_for(" ".join([l.get("name", ""), l.get("instance", ""), a.get("summary", "")]), "alertmanager")


class H(BaseHTTPRequestHandler):
    def do_POST(self):
        if self.client_address[0] not in ALLOWED:
            self.send_response(403); self.end_headers(); return
        d = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        by_icon = {}
        for a in d.get("alerts", []):
            if a.get("status") == "resolved":
                continue
            by_icon.setdefault(logo(a), []).append(a)
        for ic, alerts in by_icon.items():
            crit = any(x["labels"].get("severity") == "critical" for x in alerts)
            names = ", ".join(sorted({x["labels"].get("alertname", "alert") for x in alerts}))
            msg = "\n".join("• " + html.escape(x["annotations"].get("summary") or x["labels"].get("alertname", "")) for x in alerts)
            send(("🚨 " if crit else "⚠️ ") + names, msg, priority=1 if crit else 0,
                 sound="siren" if crit else "pushover", icon=ic)
        self.send_response(200); self.end_headers()

    def log_message(self, *a): pass


HTTPServer(("0.0.0.0", 9095), H).serve_forever()
