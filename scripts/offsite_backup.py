#!/usr/bin/env python3
"""Versleutel en controleer een afzonderlijke WBSO-back-up op STACK.

Gebruik de bestaande VPS-back-upconfiguratie en het openbare herstelcertificaat.
De bestaande vps-production-verzameling wordt niet gewijzigd.
"""
import base64
import hashlib
import http.client
import json
import os
import re
import ssl
import subprocess
import tarfile
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

CONFIG = Path('/etc/vervoerplatform-backup/stack.json')
CERTIFICATE = Path('/etc/vervoerplatform-backup/recovery-cert.pem')
APP_CONFIG = Path('/etc/wbso/wbso.env')
BACKUPS = Path('/srv/wbso/backups')
SPOOL = Path('/srv/backups/wbso-offsite')


def digest_file(path):
    sha = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            sha.update(chunk)
    return sha.hexdigest()


def select_backup(root, now):
    candidates = sorted(path for path in root.glob('wbso-*') if path.is_dir() and not path.is_symlink())
    if not candidates:
        raise RuntimeError('Geen lokale WBSO-back-up gevonden')
    source = candidates[-1]
    age = now.timestamp() - (source / 'database.dump').stat().st_mtime
    if not 0 <= age < 36 * 3600:
        raise RuntimeError('Lokale WBSO-back-up is ouder dan 36 uur')
    lines = (source / 'SHA256SUMS').read_text(encoding='ascii').splitlines()
    checks = {}
    for line in lines:
        match = re.fullmatch(r'([a-f0-9]{64})  (database\.dump|documenten\.tar\.gz)', line)
        if not match or match[2] in checks:
            raise RuntimeError('Ongeldig back-upmanifest')
        checks[match[2]] = match[1]
    if set(checks) != {'database.dump', 'documenten.tar.gz'}:
        raise RuntimeError('Onvolledig back-upmanifest')
    for name, expected in checks.items():
        path = source / name
        if path.is_symlink() or not path.is_file() or digest_file(path) != expected:
            raise RuntimeError('Lokale WBSO-back-up is onvolledig of gewijzigd')
    return source


class Dav:
    def __init__(self, config):
        url = urlsplit(config['url'])
        if url.scheme != 'https' or url.hostname != 'efcobv.stack.storage' or url.username or url.password or url.query or url.fragment or url.port not in (None, 443):
            raise RuntimeError('Onverwachte STACK-bestemming')
        self.host = url.hostname
        self.base = url.path.rstrip('/') + '/vps-wbso/'
        self.auth = 'Basic ' + base64.b64encode((config['username'] + ':' + config['password']).encode()).decode()
        self.context = ssl.create_default_context()

    def call(self, method, suffix='', path=None, data=None):
        if not re.fullmatch(r'[A-Za-z0-9._/-]*', suffix) or '..' in suffix:
            raise RuntimeError('Ongeldig extern back-uppad')
        conn = http.client.HTTPSConnection(self.host, timeout=180, context=self.context)
        try:
            headers = {'Authorization': self.auth}
            if path is not None:
                headers['Content-Length'] = str(path.stat().st_size)
                conn.putrequest(method, self.base + suffix)
                for key, value in headers.items(): conn.putheader(key, value)
                conn.endheaders()
                with path.open('rb') as stream:
                    for chunk in iter(lambda: stream.read(1024 * 1024), b''):
                        conn.send(chunk)
            else:
                conn.request(method, self.base + suffix, body=data, headers=headers)
            response = conn.getresponse()
            if not (200 <= response.status < 300 or (method == 'MKCOL' and response.status == 405)):
                raise RuntimeError(f'STACK-verzoek mislukt: HTTP {response.status}')
            if method == 'GET':
                sha = hashlib.sha256()
                size = 0
                for chunk in iter(lambda: response.read(1024 * 1024), b''):
                    sha.update(chunk)
                    size += len(chunk)
                return size, sha.hexdigest()
            response.read()
        finally:
            conn.close()


def main():
    os.umask(0o077)
    if os.geteuid() != 0:
        raise RuntimeError('Uitvoeren als root via de WBSO-back-upservice')
    now = datetime.now(timezone.utc)
    source = select_backup(BACKUPS, now)
    config = json.loads(CONFIG.read_text())
    dav = Dav(config)
    stamp = now.strftime('%Y%m%dT%H%M%SZ') + '-' + os.urandom(4).hex()
    SPOOL.mkdir(mode=0o700, parents=True, exist_ok=True)
    if SPOOL.is_symlink() or SPOOL.stat().st_uid != 0 or SPOOL.stat().st_mode & 0o077:
        raise RuntimeError('Ongeldige rechten op de tijdelijke back-upmap')
    with tempfile.TemporaryDirectory(prefix='.wbso-offsite-', dir=SPOOL) as temp:
        temp = Path(temp)
        archive = temp / 'recovery.tar.gz'
        encrypted = temp / 'recovery.cms'
        with tarfile.open(archive, 'w:gz') as tar:
            for name in ('database.dump', 'documenten.tar.gz', 'SHA256SUMS'):
                tar.add(source / name, arcname='wbso/' + name, recursive=False)
            tar.add(APP_CONFIG, arcname='wbso/wbso.env', recursive=False)
        subprocess.run(['openssl','cms','-encrypt','-binary','-aes256','-outform','DER',
                        '-in',str(archive),'-out',str(encrypted),str(CERTIFICATE)], check=True, stdout=subprocess.DEVNULL)
        size, sha = encrypted.stat().st_size, digest_file(encrypted)
        manifest = json.dumps({'created_utc':now.isoformat(), 'source':source.name, 'file':'recovery.cms',
                               'bytes':size, 'sha256':sha, 'scope':'wbso-v1'}, sort_keys=True).encode() + b'\n'
        dav.call('MKCOL')
        dav.call('MKCOL', stamp + '/')
        dav.call('PUT', stamp + '/recovery.cms', path=encrypted)
        if dav.call('GET', stamp + '/recovery.cms') != (size, sha):
            raise RuntimeError('Teruggelezen versleutelde back-up wijkt af')
        dav.call('PUT', stamp + '/manifest.json', data=manifest)
        if dav.call('GET', stamp + '/manifest.json') != (len(manifest), hashlib.sha256(manifest).hexdigest()):
            raise RuntimeError('Teruggelezen manifest wijkt af')
    print('WBSO versleuteld extern opgeslagen en teruggelezen:', stamp)


if __name__ == '__main__':
    main()
