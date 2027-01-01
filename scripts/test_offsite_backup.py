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

class RetentionTests(unittest.TestCase):
    def test_bewaart_dagelijks_maandelijks_en_nieuwste(self):
        now = datetime(2027, 1, 31, tzinfo=timezone.utc)
        current = '20270131T120000Z-00000001'
        other_today = '20270131T080000Z-00000002'
        last_month = '20261205T120000Z-00000003'
        old = '20250101T120000Z-00000004'
        keep = backup.retention_keep({current,other_today,last_month,old}, now)
        self.assertIn(current, keep)
        self.assertIn(last_month, keep)
        self.assertNotIn(old, keep)
        self.assertNotIn(other_today, keep)
    def test_toekomstige_set_stopt_opschonen(self):
        with self.assertRaises(ValueError):
            backup.retention_keep({'20280101T000000Z-00000001'}, datetime(2027,1,1,tzinfo=timezone.utc))
    def test_webdav_staat_geen_paden_buiten_de_map_toe(self):
        payload = b"""<d:multistatus xmlns:d="DAV:"><d:response><d:href>/vreemd/bestand</d:href></d:response></d:multistatus>"""
        with self.assertRaises(ValueError):
            backup.dav_children(payload,'/base/vps-wbso/','efcobv.stack.storage')

class CleanupTests(unittest.TestCase):
    def test_verwijdert_alleen_herkende_verlopen_sets_na_geldige_nieuwe_set(self):
        import json
        import xml.etree.ElementTree as ET
        now = datetime(2027,1,1,12,tzinfo=timezone.utc)
        current = '20270101T120000Z-00000001'
        old = '20250101T120000Z-00000002'
        class FakeDav:
            base='/base/vps-wbso/'
            host='efcobv.stack.storage'
            deleted=[]
            def call(self, method, suffix='', path=None, data=None, small=False):
                if method=='DELETE':
                    self.deleted.append(suffix)
                    return
                if method=='GET':
                    name=suffix.split('/')[0]
                    timestamp=datetime.strptime(name[:16],'%Y%m%dT%H%M%SZ').replace(tzinfo=timezone.utc).isoformat()
                    return json.dumps({'created_utc':timestamp,'scope':'wbso-v1','file':'recovery.cms','bytes':1,'sha256':'a'*64}).encode()
                root=ET.Element('{DAV:}multistatus')
                names = [(current,True),(old,True),('andere-map',True)] if not suffix else ([] if suffix.startswith(old) and len(self.deleted)>=2 else [('manifest.json',False),('recovery.cms',False)])
                for name,is_dir in names:
                    response=ET.SubElement(root,'{DAV:}response')
                    ET.SubElement(response,'{DAV:}href').text=self.base+suffix+name+('/' if is_dir else '')
                    ps=ET.SubElement(response,'{DAV:}propstat')
                    ET.SubElement(ps,'{DAV:}status').text='HTTP/1.1 200 OK'
                    prop=ET.SubElement(ps,'{DAV:}prop')
                    typ=ET.SubElement(prop,'{DAV:}resourcetype')
                    if is_dir: ET.SubElement(typ,'{DAV:}collection')
                return ET.tostring(root)
        dav=FakeDav()
        self.assertEqual(backup.cleanup_remote(dav,current,now),1)
        self.assertEqual(dav.deleted,[old+'/recovery.cms',old+'/manifest.json',old+'/'])

class LocalRetentionTests(unittest.TestCase):
    def test_verwijdert_alleen_oude_complete_herkenbare_sets(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            names=('wbso-20261101T120000Z-10','wbso-20270101T120000Z-11','wbso-20261001T120000Z-12')
            for name in names:
                (root/name).mkdir()
                for file in ('database.dump','documenten.tar.gz','SHA256SUMS'):
                    (root/name/file).write_bytes(b'test')
            (root/names[2]/'extra').write_text('behouden')
            current=root/names[1]
            self.assertEqual(backup.cleanup_local(root,current,datetime(2027,1,1,tzinfo=timezone.utc)),1)
            self.assertFalse((root/names[0]).exists())
            self.assertTrue(current.exists())
            self.assertTrue((root/names[2]).exists())

if __name__ == '__main__': unittest.main()
