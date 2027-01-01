import hashlib
from django.core.management.base import BaseCommand, CommandError
from administratie.models import Document

class Command(BaseCommand):
    help = 'Controleer of alle geregistreerde privébestanden aanwezig en ongewijzigd zijn.'
    def handle(self, *args, **options):
        count = 0
        failures = []
        for document in Document.objects.all().iterator():
            count += 1
            try:
                digest = hashlib.sha256()
                with document.bestand.open('rb') as stream:
                    while chunk := stream.read(1024 * 1024):
                        digest.update(chunk)
                if digest.hexdigest() != document.sha256:
                    failures.append(document.pk)
            except OSError:
                failures.append(document.pk)
        if failures:
            # Alleen interne ID's, geen titels of bestandsnamen in systeemlogs.
            raise CommandError('Privébestanden ontbreken of zijn gewijzigd; document-ID: ' + ', '.join(map(str, failures[:50])))
        self.stdout.write(f'{count} WBSO-documenten gecontroleerd; geen afwijkingen gevonden.')
