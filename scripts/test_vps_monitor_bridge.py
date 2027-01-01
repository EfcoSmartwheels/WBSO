import unittest
from vps_monitor_bridge import augment

class BridgeTest(unittest.TestCase):
    def test_goede_status_laat_bestaande_waarschuwingen_staan(self):
        data={'server':{'services':{'caddy':'active'}},'instances':[{'id':'vervoerplatform','state':'attention','warnings':['bestaand']}]}
        result=augment(data,True,True,True)
        self.assertEqual(result['instances'][0]['warnings'],['bestaand'])
        self.assertEqual(result['server']['services']['WBSO-back-up'],'active')
        self.assertEqual(result['server']['services']['caddy'],'active')
    def test_fouten_verschijnen_als_gerichte_waarschuwing(self):
        data={'server':{},'instances':[{'id':'vervoerplatform','state':'healthy','warnings':[]}]}
        result=augment(data,True,False,False)
        self.assertEqual(result['instances'][0]['state'],'attention')
        self.assertTrue(any('bestandscontrole' in w for w in result['instances'][0]['warnings']))
        self.assertTrue(any('back-up' in w for w in result['instances'][0]['warnings']))
        self.assertEqual(result['server']['services']['WBSO-app'],'active')
    def test_ontbrekende_platformkaart_wordt_niet_stilzwijgend_genegeerd(self):
        with self.assertRaises(ValueError): augment({'instances':[]},True,True,True)

class HttpProbeTest(unittest.TestCase):
    def test_onbereikbare_opmaak_wordt_als_fout_gezien(self):
        from unittest.mock import patch, MagicMock
        from vps_monitor_bridge import http_ok
        good=MagicMock(); good.__enter__.return_value.status=200
        bad=MagicMock(); bad.__enter__.return_value.status=404
        with patch('vps_monitor_bridge.urlopen',side_effect=[good,bad]):
            self.assertFalse(http_ok())
    def test_certificaatfout_wordt_als_fout_gezien(self):
        from unittest.mock import patch
        from vps_monitor_bridge import http_ok
        with patch('vps_monitor_bridge.urlopen',side_effect=OSError('TLS')):
            self.assertFalse(http_ok())

if __name__=='__main__': unittest.main()
