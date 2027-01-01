import base64
import getpass
import sys
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django_otp.plugins.otp_totp.models import TOTPDevice

class Command(BaseCommand):
    help = 'Koppel via een interactieve beheerterminal een authenticator aan één bestaande gebruiker.'
    def add_arguments(self, parser):
        parser.add_argument('username')
    def handle(self, *args, **options):
        if not sys.stdin.isatty() or not sys.stdout.isatty():
            raise CommandError('Gebruik uitsluitend een beveiligde interactieve terminal; geen uitvoer naar bestanden of logs.')
        try:
            user = get_user_model().objects.get(username=options['username'], is_active=True, is_staff=True)
        except get_user_model().DoesNotExist as exc:
            raise CommandError('Actieve staff-gebruiker niet gevonden.') from exc
        if TOTPDevice.objects.filter(user=user, confirmed=True).exists():
            raise CommandError('Er is al een actief apparaat. Verwijder een verloren apparaat eerst via de herstelprocedure.')
        device = TOTPDevice.objects.create(user=user, name='Authenticator', confirmed=False)
        try:
            key = base64.b32encode(device.bin_key).decode('ascii')
            self.stdout.write('Voer deze sleutel persoonlijk in de authenticator-app in; deel of bewaar hem niet elders:')
            self.stdout.write(key)
            token = getpass.getpass('Actuele zescijferige code: ')
            if not device.verify_token(token):
                raise CommandError('Code ongeldig; het apparaat is niet geactiveerd.')
            device.confirmed = True
            device.save(update_fields=['confirmed'])
        finally:
            if not device.confirmed:
                device.delete()
        self.stdout.write(self.style.SUCCESS('Authenticator gekoppeld. De eerstvolgende nieuwe code kan bij het inloggen worden gebruikt.'))
