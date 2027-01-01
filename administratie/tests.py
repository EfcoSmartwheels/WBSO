from datetime import date, timedelta
from django.contrib.auth.models import Permission, User
from django.test import TestCase
from django.urls import reverse
from .models import Verklaring, Project, ProjectVerklaring, Uren

class UrenToegangTest(TestCase):
    def setUp(self):
        self.a = User.objects.create_user('anna', password='een-veilig-testwachtwoord', is_staff=True)
        self.b = User.objects.create_user('bert', password='een-veilig-testwachtwoord', is_staff=True)
        self.a.user_permissions.add(*Permission.objects.filter(content_type__app_label='administratie', codename__in=['view_uren','add_uren','change_uren']))
        v = Verklaring.objects.create(nummer='S1', start=date.today()-timedelta(days=10), einde=date.today()+timedelta(days=10))
        p = Project.objects.create(naam='Testproject', omschrijving='Test')
        self.pv = ProjectVerklaring.objects.create(project=p, verklaring=v)
        p.medewerkers.add(self.a)
        self.eigen = Uren.objects.create(medewerker=self.a, projectverklaring=self.pv, datum=date.today(), minuten=60, werkzaamheden='Eigen')
        self.ander = Uren.objects.create(medewerker=self.b, projectverklaring=self.pv, datum=date.today(), minuten=120, werkzaamheden='Privé ander')
        self.client.force_login(self.a)
    def test_geen_uren_van_anderen(self):
        r = self.client.get(reverse('admin:administratie_uren_changelist'))
        self.assertContains(r, 'Eigen')
        self.assertNotContains(r, 'Privé ander')
        r = self.client.get(reverse('admin:administratie_uren_change', args=[self.ander.pk]))
        self.assertEqual(r.status_code, 302)
    def test_medewerker_is_automatisch_ingelogde_gebruiker(self):
        r = self.client.post(reverse('admin:administratie_uren_add'), {'projectverklaring':self.pv.pk,'datum':str(date.today()),'minuten':30,'werkzaamheden':'Nieuwe uren','medewerker':self.b.pk,'_save':'Opslaan'})
        self.assertEqual(r.status_code,302)
        self.assertEqual(Uren.objects.get(werkzaamheden='Nieuwe uren').medewerker, self.a)
    def test_export_alleen_eigen_uren(self):
        r = self.client.post(reverse('admin:administratie_uren_changelist'), {'action':'export_uren', '_selected_action':[self.eigen.pk,self.ander.pk]})
        self.assertContains(r, 'Eigen')
        self.assertNotContains(r, 'Privé ander')

    def test_root_verwijst_naar_admin(self):
        self.assertRedirects(self.client.get('/'), '/admin/')

    def test_startscherm_toont_rapportlinks(self):
        r = self.client.get(reverse('admin:index'))
        self.assertContains(r, 'Urenrapport per verklaring')
        self.assertContains(r, 'Aandachtspunten voor uren')

    def test_rapport_bevat_alleen_eigen_uren(self):
        r = self.client.get(reverse('urenrapport'))
        self.assertContains(r, '60 minuten')
        self.assertNotContains(r, 'bert')
    def test_rapport_weigert_ongeldige_periode(self):
        r = self.client.get(reverse('urenrapport'), {'start':'2027-12-01', 'einde':'2027-01-01'})
        self.assertContains(r, 'einddatum ligt voor de startdatum')
        self.assertContains(r, 'Totaal: 0 minuten')

    def test_geen_uren_op_niet_toegewezen_project(self):
        p = Project.objects.create(naam='Verborgen', omschrijving='Test')
        pv = ProjectVerklaring.objects.create(project=p, verklaring=self.pv.verklaring)
        r = self.client.post(reverse('admin:administratie_uren_add'), {'projectverklaring':pv.pk,'datum':str(date.today()),'minuten':30,'werkzaamheden':'Niet toegestaan','_save':'Opslaan'})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Uren.objects.filter(werkzaamheden='Niet toegestaan').exists())
    def test_medewerker_mag_geen_uren_verwijderen(self):
        self.a.user_permissions.add(Permission.objects.get(content_type__app_label='administratie', codename='delete_uren'))
        r = self.client.post(reverse('admin:administratie_uren_delete', args=[self.eigen.pk]), {'post':'yes'})
        self.assertEqual(r.status_code, 403)
        self.assertTrue(Uren.objects.filter(pk=self.eigen.pk).exists())

from tempfile import TemporaryDirectory
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from .models import Document, Voortgang, Wijziging

class ProjectEnDocumentTest(TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.settings_override = override_settings(PRIVATE_ROOT=self.tmp.name)
        self.settings_override.enable()
        self.addCleanup(self.settings_override.disable)
        self.a = User.objects.create_user('medewerker', password='een-veilig-testwachtwoord', is_staff=True)
        self.b = User.objects.create_user('andere', password='een-veilig-testwachtwoord', is_staff=True)
        self.manager = User.objects.create_superuser('beheerder', 'test@example.invalid', 'een-veilig-testwachtwoord')
        self.a.user_permissions.add(*Permission.objects.filter(content_type__app_label='administratie', codename__in=[
            'view_project','view_projectverklaring','view_verklaring','view_voortgang','add_voortgang','change_voortgang',
            'view_document','add_document','change_document','view_bewijslink','add_bewijslink']))
        self.p = Project.objects.create(naam='Eigen project', omschrijving='Toegestaan')
        self.p.medewerkers.add(self.a)
        self.q = Project.objects.create(naam='Vertrouwelijk project', omschrijving='Niet toegestaan')
        self.q.medewerkers.add(self.b)
        self.ver = Verklaring.objects.create(nummer='S1', start=date.today(), einde=date.today())
        ProjectVerklaring.objects.create(project=self.p, verklaring=self.ver)
        Voortgang.objects.create(project=self.q,auteur=self.b,datum=date.today(),titel='Geheime voortgang',inhoud='Geheim')
        self.client.force_login(self.a)

    def test_projecten_en_voortgang_afgeschermd(self):
        for model in ('project','projectverklaring','voortgang'):
            r = self.client.get(reverse(f'admin:administratie_{model}_changelist'))
            self.assertNotContains(r, 'Vertrouwelijk project')
            self.assertNotContains(r, 'Geheime voortgang')
        r = self.client.get(reverse('admin:administratie_project_change', args=[self.q.pk]))
        self.assertNotEqual(r.status_code, 200)

    def test_geen_bijdrage_aan_andermans_project(self):
        r = self.client.post(reverse('admin:administratie_voortgang_add'), {
            'project': self.q.pk, 'datum':str(date.today()), 'titel':'Gemanipuleerd', 'inhoud':'Niet toegestaan', '_save':'Opslaan'})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Voortgang.objects.filter(titel='Gemanipuleerd').exists())

    def test_upload_en_download_zijn_afgeschermd(self):
        r = self.client.post(reverse('admin:administratie_document_add'), {
            'titel':'Ontwikkelbewijs', 'project':self.p.pk, 'datum':str(date.today()),
            'bestand': SimpleUploadedFile('bewijs.txt', b'Vertrouwelijke inhoud'), '_save':'Opslaan'})
        self.assertEqual(r.status_code, 302)
        doc = Document.objects.get(titel='Ontwikkelbewijs')
        self.assertEqual(doc.auteur, self.a)
        self.assertEqual(doc.bestandsnaam, 'bewijs.txt')
        self.assertEqual(len(doc.sha256),64)
        r = self.client.get(reverse('admin:administratie_document_change', args=[doc.pk]))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'Download bewijs.txt')
        r = self.client.get(reverse('document-download', args=[doc.pk]))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(b''.join(r.streaming_content), b'Vertrouwelijke inhoud')
        self.assertEqual(r['Content-Type'], 'application/octet-stream')
        self.assertIn('attachment', r['Content-Disposition'])
        self.assertTrue(Wijziging.objects.filter(modelnaam='administratie.document', object_id=str(doc.pk)).exists())
        self.client.force_login(self.b)
        self.b.user_permissions.add(Permission.objects.get(content_type__app_label='administratie',codename='view_document'))
        r = self.client.get(reverse('document-download', args=[doc.pk]))
        self.assertEqual(r.status_code,404)
        self.client.logout()
        self.assertEqual(self.client.get(reverse('document-download', args=[doc.pk])).status_code,302)

    def test_verboden_bestandstype(self):
        r = self.client.post(reverse('admin:administratie_document_add'), {
            'titel':'Script', 'project':self.p.pk, 'datum':str(date.today()),
            'bestand': SimpleUploadedFile('bestand.html', b'<script></script>'), '_save':'Opslaan'})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Document.objects.filter(titel='Script').exists())

    def test_wijziging_met_oude_en_nieuwe_waarden(self):
        self.client.force_login(self.manager)
        r = self.client.post(reverse('admin:administratie_project_change', args=[self.p.pk]), {
            'naam':'Aangepast', 'omschrijving':'Nieuwe tekst', 'actief':'on', 'medewerkers':[self.a.pk], '_save':'Opslaan'})
        self.assertEqual(r.status_code,302)
        log = Wijziging.objects.get(modelnaam='administratie.project', object_id=str(self.p.pk))
        self.assertEqual(log.voor['naam'],'Eigen project')
        self.assertEqual(log.na['naam'],'Aangepast')
        self.assertEqual(log.na['medewerkers'],[self.a.pk])

    def test_projectdossier_toegang_en_inhoud(self):
        import io
        import zipfile
        from django.core.files.base import ContentFile
        doc = Document.objects.create(project=self.p, auteur=self.a, datum=date.today(), titel='Bewijs', bestand=ContentFile(b'Bewijs inhoud', name='resultaat.txt'))
        Uren.objects.create(medewerker=self.a, projectverklaring=ProjectVerklaring.objects.get(project=self.p), datum=date.today(), minuten=90, werkzaamheden='=kwaadaardige formule')
        url = reverse('projectdossier', args=[self.p.pk])
        self.assertEqual(self.client.get(url).status_code,403)
        self.client.force_login(self.manager)
        today = str(date.today())
        response = self.client.get(url, {'start':today,'einde':today,'download':'1'})
        self.assertEqual(response.status_code,200)
        archive = zipfile.ZipFile(io.BytesIO(b''.join(response.streaming_content)))
        self.assertEqual(archive.read(f'documenten/{doc.pk}'), b'Bewijs inhoud')
        self.assertIn("'=kwaadaardige formule", archive.read('uren.csv').decode('utf-8-sig'))
        self.assertIn('resultaat.txt', archive.read('documenten.csv').decode('utf-8-sig'))

    def test_aandachtspunten_tonen_geen_andere_projecten(self):
        self.client.force_login(self.a)
        self.a.user_permissions.add(Permission.objects.get(content_type__app_label='administratie',codename='view_uren'))
        r = self.client.get(reverse('aandachtspunten'))
        self.assertContains(r,'Eigen project')
        self.assertNotContains(r,'Vertrouwelijk project')

    def test_bestand_is_niet_via_een_wijziging_te_vervangen(self):
        from django.core.files.base import ContentFile
        doc = Document.objects.create(project=self.p, auteur=self.a, datum=date.today(), titel='Origineel', bestand=ContentFile(b'oud', name='oud.txt'))
        r = self.client.post(reverse('admin:administratie_document_change', args=[doc.pk]), {
            'titel':'Aangepast', 'datum':str(date.today()), 'bestand': SimpleUploadedFile('nieuw.txt', b'nieuw'), '_save':'Opslaan'})
        self.assertEqual(r.status_code, 302)
        doc.refresh_from_db()
        with doc.bestand.open('rb') as f:
            self.assertEqual(f.read(), b'oud')
        self.assertEqual(doc.bestandsnaam, 'oud.txt')

    def test_medewerker_met_extra_projectrechten_kan_project_niet_wijzigen(self):
        self.a.user_permissions.add(Permission.objects.get(content_type__app_label='administratie', codename='change_project'))
        r = self.client.post(reverse('admin:administratie_project_change', args=[self.p.pk]), {'naam':'Fraude','omschrijving':'Niet toegestaan','_save':'Opslaan'})
        self.assertEqual(r.status_code,403)
        self.p.refresh_from_db()
        self.assertEqual(self.p.naam,'Eigen project')

    def test_bestandscontrole_signaleert_gewijzigde_bestanden(self):
        from django.core.files.base import ContentFile
        from django.core.management import call_command
        from django.core.management.base import CommandError
        from io import StringIO
        doc=Document.objects.create(project=self.p,auteur=self.a,datum=date.today(),titel='Controle',bestand=ContentFile(b'goed',name='controle.txt'))
        out=StringIO()
        call_command('wbso_controle_bestanden', stdout=out)
        self.assertIn('geen afwijkingen',out.getvalue())
        with open(doc.bestand.path,'wb') as stream: stream.write(b'gewijzigd')
        with self.assertRaises(CommandError): call_command('wbso_controle_bestanden', stdout=StringIO())

class BeveiligdeAanmeldingTest(TestCase):
    def setUp(self):
        from django.contrib import admin
        from django_otp.admin import OTPAdminAuthenticationForm
        self.user = User.objects.create_user('login-gebruiker', password='een-veilig-testwachtwoord', is_staff=True)
        self.original_form = admin.site.login_form
        self.original_template = admin.site.login_template
        admin.site.login_form = OTPAdminAuthenticationForm
        admin.site.login_template = 'otp/admin111/login.html'
        self.addCleanup(setattr, admin.site, 'login_form', self.original_form)
        self.addCleanup(setattr, admin.site, 'login_template', self.original_template)

    @override_settings(PRODUCTION=True)
    def test_wachtwoord_alleen_geeft_geen_toegang_en_otp_wel(self):
        from django_otp.plugins.otp_totp.models import TOTPDevice
        from django_otp.oath import totp
        device = TOTPDevice.objects.create(user=self.user, name='Authenticator', confirmed=True)
        url = reverse('admin:login')
        r = self.client.post(url, {'username':self.user.username,'password':'een-veilig-testwachtwoord'})
        self.assertEqual(r.status_code,200)
        self.assertNotIn('_auth_user_id', self.client.session)
        code = str(totp(device.bin_key)).zfill(device.digits)
        r = self.client.post(url, {'username':self.user.username,'password':'een-veilig-testwachtwoord',
                                   'otp_device':device.persistent_id,'otp_token':code})
        self.assertEqual(r.status_code,302)
        self.assertEqual(self.client.get(reverse('admin:index')).status_code,200)

    @override_settings(PRODUCTION=True)
    def test_onjuiste_otp_en_apparaat_van_ander_worden_geweigerd(self):
        from django_otp.plugins.otp_totp.models import TOTPDevice
        from django_otp.oath import totp
        andere = User.objects.create_user('ander',password='een-veilig-testwachtwoord',is_staff=True)
        device = TOTPDevice.objects.create(user=andere,name='Authenticator',confirmed=True)
        r = self.client.post(reverse('admin:login'), {'username':self.user.username,'password':'een-veilig-testwachtwoord',
            'otp_device':device.persistent_id,'otp_token':str(totp(device.bin_key)).zfill(device.digits)})
        self.assertEqual(r.status_code,200)
        self.assertNotIn('_auth_user_id', self.client.session)

class AccountLockoutTest(TestCase):
    def test_herhaalde_foute_wachtwoorden_blokkeren_aanmelding(self):
        User.objects.create_user('doelwit',password='een-veilig-testwachtwoord',is_staff=True)
        url = reverse('admin:login')
        for _ in range(5):
            self.client.post(url, {'username':'doelwit','password':'fout-wachtwoord'})
        r = self.client.post(url, {'username':'doelwit','password':'een-veilig-testwachtwoord'})
        self.assertEqual(r.status_code,429)
        self.assertNotIn('_auth_user_id', self.client.session)


class UploadScanTest(TestCase):
    @override_settings(PRODUCTION=True, WBSO_CLAMDSCAN='/test/clamdscan')
    def test_scanner_weigert_infectie_en_storing_en_zet_bestandsterug(self):
        from unittest.mock import patch
        from django.core.exceptions import ValidationError
        from .models import validate_document
        upload = SimpleUploadedFile('bewijs.txt', b'voorbeeld')
        with patch('administratie.scan.subprocess.run') as scanner:
            scanner.return_value.returncode = 1
            with self.assertRaises(ValidationError): validate_document(upload)
            self.assertEqual(upload.tell(),0)
            scanner.return_value.returncode = 2
            with self.assertRaises(ValidationError): validate_document(upload)
            scanner.return_value.returncode = 0
            validate_document(upload)
            self.assertEqual(upload.tell(),0)

class PersoonlijkeUrenInvoerTest(TestCase):
    def setUp(self):
        from django.utils import timezone
        self.today = timezone.localdate()
        self.a = User.objects.create_user('medewerker-a', password='een-veilig-testwachtwoord', is_staff=True)
        self.b = User.objects.create_user('medewerker-b', password='een-veilig-testwachtwoord', is_staff=True)
        perms = Permission.objects.filter(content_type__app_label='administratie', codename__in=['view_uren','add_uren','change_uren'])
        self.a.user_permissions.add(*perms)
        self.verklaring = Verklaring.objects.create(nummer='S1', start=self.today-timedelta(days=30), einde=self.today+timedelta(days=30))
        self.project = Project.objects.create(naam='Eigen project', omschrijving='Technisch werk')
        self.project.medewerkers.add(self.a)
        self.pv = ProjectVerklaring.objects.create(project=self.project, verklaring=self.verklaring)
        self.andere_project = Project.objects.create(naam='Ander project', omschrijving='Afgeschermd')
        self.andere_pv = ProjectVerklaring.objects.create(project=self.andere_project, verklaring=self.verklaring)
        self.ander = Uren.objects.create(medewerker=self.b, projectverklaring=self.andere_pv, datum=self.today, minuten=15, werkzaamheden='Andere medewerker')
        self.client.force_login(self.a)

    def data(self, **overrides):
        result = {'datum':str(self.today), 'projectverklaring':self.pv.pk, 'uren':1, 'minuten':30,
                  'werkzaamheden':'Technisch ontwerp getest', 'week':str(self.today)}
        result.update(overrides)
        return result

    def test_invoer_en_historie(self):
        from django.contrib.admin.models import LogEntry
        from .models import Wijziging
        r = self.client.post(reverse('uren-invoer'), self.data(medewerker=self.b.pk))
        self.assertEqual(r.status_code,302)
        entry = Uren.objects.get(werkzaamheden='Technisch ontwerp getest')
        self.assertEqual((entry.medewerker, entry.minuten), (self.a,90))
        log = Wijziging.objects.get(modelnaam='administratie.uren',object_id=str(entry.pk))
        self.assertIsNone(log.voor)
        self.assertEqual(log.na['minuten'],90)
        self.assertTrue(LogEntry.objects.filter(user=self.a, object_id=str(entry.pk)).exists())
        r = self.client.get(r.url)
        self.assertContains(r, 'Technisch ontwerp getest')
        self.assertContains(r, '1u 30m')
        self.assertNotContains(r, 'Andere medewerker')

    def test_bewerken_legitimiteit_en_oude_waarden(self):
        from .models import Wijziging
        entry=Uren.objects.create(medewerker=self.a,projectverklaring=self.pv,datum=self.today,minuten=60,werkzaamheden='Voor wijziging')
        url=reverse('uren-invoer-wijzigen',args=[entry.pk])
        self.assertContains(self.client.get(url),'Voor wijziging')
        r=self.client.post(url,self.data(uren=2,minuten=5,werkzaamheden='Na wijziging'))
        self.assertEqual(r.status_code,302)
        entry.refresh_from_db()
        self.assertEqual((entry.minuten,entry.werkzaamheden),(125,'Na wijziging'))
        log=Wijziging.objects.get(modelnaam='administratie.uren',object_id=str(entry.pk))
        self.assertEqual((log.voor['minuten'],log.na['minuten']),(60,125))

    def test_andermans_uren_en_project_blijven_afgeschermd(self):
        url=reverse('uren-invoer-wijzigen',args=[self.ander.pk])
        self.assertEqual(self.client.get(url).status_code,404)
        self.assertEqual(self.client.post(url,self.data()).status_code,404)
        r=self.client.post(reverse('uren-invoer'),self.data(projectverklaring=self.andere_pv.pk))
        self.assertEqual(r.status_code,200)
        self.assertFalse(Uren.objects.filter(medewerker=self.a).exists())

    def test_ongeldige_duur_en_toekomst_worden_geweigerd(self):
        for fields in ({'uren':0,'minuten':0},{'uren':24,'minuten':1}, {'datum':str(self.today+timedelta(days=1))}):
            r=self.client.post(reverse('uren-invoer'),self.data(**fields))
            self.assertEqual(r.status_code,200)
        self.assertFalse(Uren.objects.filter(medewerker=self.a).exists())

    def test_invoer_vereist_rechten_en_csrf(self):
        from django.test import Client
        strict=Client(enforce_csrf_checks=True)
        strict.force_login(self.a)
        self.assertEqual(strict.post(reverse('uren-invoer'),self.data()).status_code,403)
        self.a.user_permissions.remove(Permission.objects.get(content_type__app_label='administratie',codename='add_uren'))
        self.a=User.objects.get(pk=self.a.pk)
        self.client.force_login(self.a)
        self.assertEqual(self.client.post(reverse('uren-invoer'),self.data()).status_code,403)

    def test_weeknavigatie_en_leesbare_startlink(self):
        monday=self.today-timedelta(days=self.today.weekday())
        current=self.client.get(reverse('uren-invoer'))
        self.assertContains(current, 'value="'+str(self.today)+'"')
        r=self.client.get(reverse('uren-invoer'),{'week':str(monday-timedelta(days=7))})
        self.assertContains(r,'Vorige week')
        self.assertContains(r,'Volgende week')
        self.assertNotContains(r,'Andere medewerker')
        self.assertContains(self.client.get(reverse('admin:index')),'Uren invoeren en weekoverzicht bekijken')
