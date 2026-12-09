"""Inspect a single configured endpoint without subnet scans or write requests."""
import http.client
import shutil
import socket
import subprocess
from pathlib import Path

PORTS = {22: "ssh", 23: "telnet", 80: "http", 443: "https", 502: "modbus",
         1883: "mqtt", 4840: "opc-ua", 8080: "http-alt", 8443: "https-alt", 8883: "mqtt-tls"}


def command(args):
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=5)
        return {"exit": p.returncode, "output": (p.stdout + p.stderr).strip()}
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"error": str(exc)}


def endpoint(driver):
    import time
    ports = {}
    targets = {**PORTS, driver.port: "modbus"}
    for port, expected in targets.items():
        entry = ports[port] = {"conventional_service": expected}
        try:
            with socket.create_connection((driver.host, port), timeout=0.8):
                entry["state"] = "open"
        except OSError as exc:
            entry.update(state="no_connection", error=str(exc), errno=exc.errno)
        if entry["state"] == "open" and expected in ("http", "https", "http-alt", "https-alt"):
            factory = http.client.HTTPSConnection if expected.startswith("https") else http.client.HTTPConnection
            client = factory(driver.host, port, timeout=1.5)
            try:
                client.request("HEAD", "/")
                response = client.getresponse()
                entry["http"] = {"status": response.status, "headers": dict(response.getheaders())}
            except (OSError, http.client.HTTPException) as exc:
                entry["http_error"] = str(exc)
            finally:
                client.close()
        time.sleep(0.35)
    app = Path("/Applications/Tailscale.app/Contents/MacOS/Tailscale")
    tailscale = shutil.which("tailscale") or (str(app) if app.exists() else None)
    identification = driver.snapshot({"control_major", "control_minor", "control_micro"})
    version = identification["derived"].get("control_version")
    return {
        "host": driver.host, "ports": ports,
        "route": command(["route", "-n", "get", driver.host]),
        "arp": command(["arp", "-n", driver.host]),
        "tailscale": command([tailscale, "status", "--peers=false"]) if tailscale else {"error": "Executable not found"},
        "identification": {"control_version": version, "model": None,
                           "genesis_9_candidate": version.startswith("9.") if version else None},
        "modbus": identification,
    }
