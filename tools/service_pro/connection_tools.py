"""Local connection profiles and passive device inventory."""
import errno
import ipaddress
import logging
import json
import re
import socket
import subprocess
import time
from contextlib import closing


def profiles(database, operation=None, name=None, configuration=None):
    with closing(database()) as db, db:
        db.execute('CREATE TABLE IF NOT EXISTS profiles(name TEXT PRIMARY KEY, config TEXT NOT NULL)')
        if operation:
            if not isinstance(name, str) or not name.strip() or len(name.strip()) > 80:
                raise ValueError('Anna profiilille nimi (1–80 merkkiä)')
            name = name.strip()
            if operation == 'save':
                db.execute('INSERT OR REPLACE INTO profiles VALUES (?,?)', (name, json.dumps(configuration)))
            elif operation == 'delete':
                db.execute('DELETE FROM profiles WHERE name=?', (name,))
        return {'profiles': [{'name': name, 'config': json.loads(config)}
                             for name, config in db.execute('SELECT name, config FROM profiles ORDER BY name COLLATE NOCASE')]}


def usb_ports():
    try:
        from serial.tools.list_ports import comports
    except ImportError:
        return {'ports': [], 'message': 'Asenna pyserial USB-yhteyttä varten'}
    ports = []
    for p in sorted(comports()):
        emmy = ((p.vid, p.pid, p.product) == (0x03eb, 0x6119, 'NIBE EMMY COM')
                and p.device.startswith('/dev/cu.usbmodem'))
        ftdi = (p.vid, p.pid) == (0x0403, 0x6001)
        ports.append({'device': p.device, 'description': p.description, 'product': p.product,
                      'vid_pid': f'{p.vid:04X}:{p.pid:04X}' if p.vid is not None and p.pid is not None else None,
                      'kind': 'emmy' if emmy else 'ftdi' if ftdi else 'usb' if p.vid is not None else 'serial'})
    return {'ports': ports}


def lan_devices():
    result = subprocess.run(['/usr/sbin/arp', '-an'], capture_output=True, text=True, timeout=3, check=True)
    devices = []
    for line in result.stdout.splitlines():
        match = re.search(r'\(([\d.]+)\) at ((?:[0-9a-f]{1,2}:){5}[0-9a-f]{1,2}) on (\S+)', line, re.I)
        if not match:
            continue
        host, mac, interface = match.groups()
        address = ipaddress.IPv4Address(host)
        if (address.is_loopback or address.is_multicast or address.is_unspecified
                or int(mac.split(':')[0], 16) & 1):
            continue
        devices.append({'host': host, 'mac': mac, 'interface': interface})
    return {'devices': devices}


def connection_check(c):
    mode = c['mode']
    if mode == 'demo':
        return {'message': 'Simulaatio: synteettiset arvot. Fyysistä yhteyttä ei testattu.'}
    if mode == 'ouman_native':
        from drivers.ouman.native import resolve_port
        try:
            path = resolve_port(c['serial'])
        except OSError as error:
            return {'ok': False, 'message': str(error)}
        ports = usb_ports()
        known = any(p['device'] == path for p in ports['ports'])
        return {'ok': known, 'message': f'{path} · {"sarjaportti näkyy" if known else "tarkista portti"}'}
    if mode in ('rtu', 'nibe'):
        inventory = usb_ports()
        if 'message' in inventory:
            return inventory
        candidates = [p for p in inventory['ports']
                      if (not c['serial'] or p['device'] == c['serial'])
                      and (mode != 'nibe' or p['kind'] == 'emmy')
                      and (mode != 'rtu' or p['vid_pid'] != '03EB:6119')]
        if len(candidates) != 1:
            return {'message': f'Sopivia sarjaportteja: {len(candidates)}. Tarkista kytkentä ja porttivalinta.'}
        return {'message': f"{candidates[0]['device']} näkyy macOS:ssä. Porttia ei avattu."}
    return tcp_check(c['host'], c['port'])


def error_details(error, stage):
    code = getattr(error, 'code', None)
    if isinstance(error, socket.gaierror):
        code = f'DNS_{error.errno}'
    elif isinstance(error, socket.timeout):
        code = 'ETIMEDOUT'
    elif isinstance(error, OSError) and error.errno is not None:
        code = f'{errno.errorcode.get(error.errno, "ERRNO")} ({error.errno})'
    return {'stage': stage, 'code': code or type(error).__name__, 'message': str(error)}


def log_error(error, stage, host, port):
    details = error_details(error, stage)
    logging.getLogger('openhvac').exception(
        '%s %s:%s [%s]', stage, host, port, details['code'])
    return details


def tcp_check(host, port):
    start = time.monotonic()
    try:
        with socket.create_connection((host, port), timeout=2) as connection:
            peer = connection.getpeername()[0]
    except OSError as error:
        return {'ok': False, **log_error(error, 'tcp_connect', host, port)}
    elapsed = round((time.monotonic() - start) * 1000)
    return {'ok': True, 'message': f'TCP {peer}:{port} vastasi ({elapsed} ms). Modbus-protokollaa ei testattu.'}
