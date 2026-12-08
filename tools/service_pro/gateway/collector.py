#!/usr/bin/env python3
"""Read-only site collector for Linux. Systemd owns process supervision."""
import importlib
import json
import os
import signal
import sys
import time
from pathlib import Path


def main():
    if len(sys.argv)!=2:
        raise SystemExit('Usage: collector.py /path/to/local-gateway.json')
    config_file=Path(sys.argv[1])
    if not config_file.is_file() or config_file.stat().st_mode & 0o077:
        raise SystemExit('Use a gateway configuration readable only by the service account')
    configuration=json.loads(config_file.read_text())
    root=Path(__file__).resolve().parents[1]
    sys.path.insert(0,str(root))
    os.environ.setdefault('OPENHVAC_DATA','/var/lib/openhvac-gateway')
    service=importlib.import_module('service')
    engine=service.E
    connection=configuration['connection']
    allowed={'tcp','rtu','thermia','nibe_tcp','mango'}
    if connection.get('mode') not in allowed:
        raise SystemExit('Transport is unavailable on the read-only gateway')
    c=service.config(connection)
    token=configuration.get('ha_token')
    destination=service.DATA/'heartbeat.json'
    halted=False

    def halt(*_):
        nonlocal halted
        halted=True

    signal.signal(signal.SIGTERM,halt)
    signal.signal(signal.SIGINT,halt)
    reconnect_at=0
    backoff=5
    try:
        while not halted:
            now=time.time()
            state=engine.state()
            if now>=reconnect_at and not state['connected']:
                engine.start(c,ha_token=token)
                reconnect_at=now+backoff
                backoff=min(120,backoff*2)
            if state.get('status')=='live':
                backoff=5
            heartbeat=dict(time=now,coverage=sum(row.get('value') is not None for row in state.get('rows',[])),
                           status=state.get('status','starting'),sample=state.get('time'))
            partial=destination.with_suffix('.tmp')
            partial.write_text(json.dumps(heartbeat))
            partial.replace(destination)
            time.sleep(2)
    finally:
        engine.disconnect()
        if engine.thread:
            engine.thread.join()


if __name__=='__main__':
    main()
