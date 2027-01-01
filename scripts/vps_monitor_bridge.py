#!/usr/bin/env python3
"""Vul de bestaande, geschoonde VPS-status aan met WBSO-status.

Draait als ExecStartPost van de bestaande root-collector, zonder zijn broncode
of portaltemplates te wijzigen. Publiceert geen persoonsgegevens of secrets.
"""
import grp
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path
from urllib.request import Request, urlopen

DEST = Path('/var/lib/mobiportal-admin/status.json')

def systemd(unit, field):
    try:
        return subprocess.run(['systemctl','show',unit,'-p',field,'--value'], capture_output=True,
                              text=True, timeout=5, check=True).stdout.strip()
    except (subprocess.SubprocessError, OSError):
        return 'unknown'

def http_ok():
    try:
        # Gebruik de echte HTTPS-route: ook certificaat, Caddy en statische
        # opmaak tellen mee voor de bruikbaarheid van de aanmeldpagina.
        for url in ('https://wbso.smartwheels.nl/admin/login/',
                    'https://wbso.smartwheels.nl/static/admin/css/base.css'):
            with urlopen(Request(url, method='HEAD'), timeout=5) as response:
                if response.status != 200:
                    return False
        return True
    except Exception:
        return False

def scanner_ok():
    if systemd('clamav-daemon.service','ActiveState') != 'active' or systemd('clamav-freshclam.service','ActiveState') != 'active':
        return False
    try:
        signatures = list(Path('/var/lib/clamav').glob('daily.c[vl]d'))
        if not signatures or max(p.stat().st_mtime for p in signatures) < __import__('time').time() - 3 * 86400:
            return False
        result = subprocess.run(['runuser','-u','wbso','--','/usr/bin/clamdscan','--no-summary','-'],
                                input=b'onschuldig WBSO-controlebestand', stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, timeout=15, check=False)
        return result.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False

def backup_ok():
    if systemd('wbso-offsite-backup.timer','ActiveState') != 'active':
        return False
    if systemd('wbso-offsite-backup.service','Result') != 'success':
        return False
    try:
        log = subprocess.run(['journalctl','-u','wbso-offsite-backup.service','--since=-36 hours',
                              '-n','100','--no-pager','-o','cat'],capture_output=True, text=True, timeout=5, check=True).stdout
        return bool(re.search(r'WBSO versleuteld extern opgeslagen en teruggelezen: \d{8}T\d{6}Z-[a-f0-9]{8}', log)
                    and 'WBSO-retentie gecontroleerd;' in log)
    except (OSError, subprocess.SubprocessError):
        return False

def augment(data, app_ok, scan_ok, copies_ok):
    statuses = {'WBSO-app': app_ok, 'WBSO-bestandscontrole': scan_ok, 'WBSO-back-up': copies_ok}
    services = data.setdefault('server', {}).setdefault('services', {})
    services.update({name: 'active' if ok else 'attention' for name, ok in statuses.items()})
    warnings = []
    if not app_ok: warnings.append('WBSO: applicatie of aanmeldscherm niet bereikbaar')
    if not scan_ok: warnings.append('WBSO: bestandscontrole niet beschikbaar of virusdefinities verouderd')
    if not copies_ok: warnings.append('WBSO: versleutelde back-up of retentie niet aantoonbaar actueel')
    for instance in data.get('instances', []):
        if instance.get('id') == 'vervoerplatform':
            instance.setdefault('warnings', []).extend(warnings)
            if warnings: instance['state'] = 'attention'
            break
    else:
        raise ValueError('Bestaande platformkaart ontbreekt; status niet overschreven')
    return data

def main():
    data = json.loads(DEST.read_text())
    data = augment(data, systemd('wbso.service','ActiveState') == 'active' and http_ok(), scanner_ok(), backup_ok())
    fd, filename = tempfile.mkstemp(dir=DEST.parent, prefix='.wbso-status-')
    try:
        with os.fdopen(fd,'w') as stream:
            json.dump(data, stream, ensure_ascii=False)
        os.chmod(filename,0o640)
        os.chown(filename,0,grp.getgrnam('mobiportal-admin').gr_gid)
        os.replace(filename,DEST)
    finally:
        if os.path.exists(filename): os.unlink(filename)

if __name__ == '__main__':
    main()
