from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand

# Geen rechten op gebruikers, rollen, OTP-apparaten of wijzigingshistorie.
MEDEWERKER = {
    'view_project', 'view_verklaring', 'view_projectverklaring',
    'view_uren', 'add_uren', 'change_uren',
    'view_voortgang', 'add_voortgang', 'change_voortgang',
    'view_bewijslink', 'add_bewijslink', 'change_bewijslink',
    'view_document', 'add_document', 'change_document',
}
ADMINISTRATEUR = MEDEWERKER | {
    'beheer_alle_uren', 'add_project', 'change_project',
    'add_verklaring', 'change_verklaring', 'add_projectverklaring', 'change_projectverklaring',
    'view_kosten', 'add_kosten', 'change_kosten',
}

class Command(BaseCommand):
    help = 'Maak de vaste WBSO-groepen aan of herstel hun rechten.'
    def handle(self, *args, **options):
        for name, codes in [('WBSO medewerker', MEDEWERKER), ('WBSO administrateur', ADMINISTRATEUR)]:
            permissions = list(Permission.objects.filter(content_type__app_label='administratie', codename__in=codes))
            if {p.codename for p in permissions} != codes:
                raise RuntimeError('Niet alle rechten bestaan; voer eerst migrate uit.')
            group, _ = Group.objects.get_or_create(name=name)
            group.permissions.set(permissions)
            self.stdout.write(f'{name}: {len(permissions)} rechten ingesteld')
