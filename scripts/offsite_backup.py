#!/usr/bin/env python3
"""Versleutel en controleer een afzonderlijke WBSO-back-up op STACK.

Gebruik de bestaande VPS-back-upconfiguratie en het openbare herstelcertificaat.
De bestaande vps-production-verzameling wordt niet gewijzigd.
"""
import base64
import hashlib
import fcntl
import http.client
import json
import os
import re
import ssl
import subprocess
import tarfile
import tempfile
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.parse import urlsplit, unquote
import xml.etree.ElementTree as ET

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

    def call(self, method, suffix='', path=None, data=None, small=False):
        if not re.fullmatch(r'[A-Za-z0-9._/-]*', suffix) or '..' in suffix:
            raise RuntimeError('Ongeldig extern back-uppad')
        conn = http.client.HTTPSConnection(self.host, timeout=180, context=self.context)
        try:
            headers = {'Authorization': self.auth}
            if method == 'PROPFIND': headers['Depth'] = '1'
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
            if small:
                payload = response.read(1024 * 1024 + 1)
                if len(payload) > 1024 * 1024: raise RuntimeError('Onverwacht groot STACK-antwoord')
                return payload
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



STAMP = re.compile(r'\d{8}T\d{6}Z-[a-f0-9]{8}')

def retention_keep(stamps, now):
    daily, monthly = {}, {}
    month_index = now.year * 12 + now.month
    for stamp in sorted(stamps):
        if not STAMP.fullmatch(stamp):
            raise ValueError('Ongeldige setnaam')
        day = datetime.strptime(stamp[:16], '%Y%m%dT%H%M%SZ').date()
        if day > now.date():
            raise ValueError('Toekomstige back-up; geen opruiming')
        if day >= now.date() - timedelta(days=29):
            daily[day] = stamp
        if month_index - (day.year * 12 + day.month) < 12:
            monthly[(day.year, day.month)] = stamp
    return set(daily.values()) | set(monthly.values()) | ({max(stamps)} if stamps else set())

def dav_children(payload, parent_path, hostname):
    parent_path = unquote(parent_path).rstrip('/') + '/'
    result = {}
    for response in ET.fromstring(payload).findall('{DAV:}response'):
        parsed = urlsplit(response.findtext('{DAV:}href', ''))
        if parsed.netloc and parsed.hostname != hostname:
            raise ValueError('Onverwachte WebDAV-host')
        path = unquote(parsed.path)
        if path.rstrip('/') == parent_path.rstrip('/'):
            continue
        if not path.startswith(parent_path):
            raise ValueError('Onverwacht WebDAV-pad')
        name = path[len(parent_path):].rstrip('/')
        if not name or '/' in name or name in {'.','..'} or name in result:
            raise ValueError('Ongeldig WebDAV-object')
        good = [p for p in response.findall('{DAV:}propstat') if ' 200 ' in p.findtext('{DAV:}status', '')]
        if len(good) != 1:
            raise ValueError('Onbruikbare WebDAV-eigenschappen')
        result[name] = good[0].find('.//{DAV:}collection') is not None
    return result

def cleanup_remote(dav, current, now):
    folders = dav_children(dav.call('PROPFIND', small=True), dav.base, dav.host)
    completed = set()
    for name, is_dir in folders.items():
        if not is_dir or not STAMP.fullmatch(name):
            continue
        members = dav_children(dav.call('PROPFIND', name+'/', small=True), dav.base+name+'/', dav.host)
        if members != {'manifest.json':False, 'recovery.cms':False}:
            continue
        try:
            info = json.loads(dav.call('GET', name+'/manifest.json', small=True))
            created = datetime.fromisoformat(info['created_utc'])
            valid = (info['scope']=='wbso-v1' and info['file']=='recovery.cms'
                     and type(info['bytes']) is int and info['bytes'] > 0
                     and re.fullmatch(r'[a-f0-9]{64}',info['sha256'])
                     and created.tzinfo is not None and created.astimezone(timezone.utc).strftime('%Y%m%dT%H%M%SZ') == name[:16])
        except (ValueError, KeyError, TypeError):
            continue
        if valid:
            completed.add(name)
    if current not in completed:
        raise ValueError('Huidige gecontroleerde set ontbreekt; geen opruiming')
    keep = retention_keep(completed, now) | {current}
    for name in sorted(completed - keep):
        dav.call('DELETE', name+'/recovery.cms')
        dav.call('DELETE', name+'/manifest.json')
        if dav_children(dav.call('PROPFIND',name+'/',small=True), dav.base+name+'/', dav.host):
            raise ValueError('Back-upmap veranderde tijdens opruimen')
        dav.call('DELETE', name+'/')
    return len(keep)


def cleanup_local(root, current, now):
    """Behoud lokale sets 30 dagen; raak onbekende/onvolledige sets niet aan."""
    removed = 0
    expected = {'database.dump', 'documenten.tar.gz', 'SHA256SUMS'}
    for directory in root.iterdir():
        match = re.fullmatch(r'wbso-(\d{8}T\d{6}Z)-\d+', directory.name)
        if not match or directory == current or directory.is_symlink() or not directory.is_dir():
            continue
        try:
            day = datetime.strptime(match[1], '%Y%m%dT%H%M%SZ').date()
        except ValueError:
            continue
        if day >= now.date() - timedelta(days=29):
            continue
        members = list(directory.iterdir())
        if {p.name for p in members} != expected or any(p.is_symlink() or not p.is_file() for p in members):
            continue
        for member in members:
            member.unlink()
        directory.rmdir()
        removed += 1
    return removed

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
    lock = (SPOOL / 'backup.lock').open('w')
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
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
    print('WBSO versleuteld extern opgeslagen en teruggelezen:', stamp, flush=True)
    retained = cleanup_remote(dav, stamp, now)
    print('WBSO-retentie gecontroleerd; herstelpunten behouden:', retained, flush=True)
    removed = cleanup_local(BACKUPS, source, now)
    print('WBSO-lokale retentie gecontroleerd; sets verwijderd:', removed)


if __name__ == '__main__':
    main()
