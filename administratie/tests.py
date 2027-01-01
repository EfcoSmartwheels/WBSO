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
