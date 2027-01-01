import hashlib
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch
import offsite_backup as backup

class OffsiteTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / 'wbso-20270101T010000Z-10'
        self.source.mkdir()
        for name, value in [('database.dump',b'database'),('documenten.tar.gz',b'documenten')]:
            (self.source/name).write_bytes(value)
        self.write_manifest()
    def write_manifest(self):
        lines = [backup.digest_file(self.source/n) + '  ' + n for n in ('database.dump','documenten.tar.gz')]
        (self.source/'SHA256SUMS').write_text('\n'.join(lines)+'\n')
    def test_selectie_en_integriteit(self):
        self.assertEqual(backup.select_backup(self.root, datetime.now(timezone.utc)),self.source)
        (self.source/'database.dump').write_bytes(b'gewijzigd')
        with self.assertRaises(RuntimeError): backup.select_backup(self.root, datetime.now(timezone.utc))
    def test_oude_of_onvolledige_backup_wordt_geweigerd(self):
        (self.source/'SHA256SUMS').write_text('kapot')
        with self.assertRaises(RuntimeError): backup.select_backup(self.root, datetime.now(timezone.utc))
        self.write_manifest()
        with self.assertRaises(RuntimeError): backup.select_backup(self.root, datetime.now(timezone.utc)+timedelta(days=2))
    def test_onverwachte_bestemming_wordt_geweigerd(self):
        with self.assertRaises(RuntimeError):
            backup.Dav({'url':'https://example.com/','username':'test','password':'test'})
    def test_onjuist_extern_pad_wordt_geweigerd(self):
        dav = backup.Dav({'url':'https://efcobv.stack.storage/base/','username':'test','password':'test'})
        with self.assertRaises(RuntimeError): dav.call('GET','../ander-bestand')

if __name__ == '__main__': unittest.main()
