"""Uploadcontrole: productie accepteert geen bestand als de scanner faalt."""
import subprocess
from django.conf import settings
from django.core.exceptions import ValidationError

def scan_upload(file):
    try:
        file.seek(0)
        content = file.read()
        result = subprocess.run([settings.WBSO_CLAMDSCAN, '--no-summary', '-'], input=content,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                timeout=45, check=False)
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValidationError('Bestandscontrole niet beschikbaar. Probeer later opnieuw of neem contact op met beheer.') from exc
    finally:
        file.seek(0)
    if result.returncode == 1:
        raise ValidationError('Bestand geweigerd door de bestandscontrole.')
    if result.returncode != 0:
        raise ValidationError('Bestandscontrole niet beschikbaar. Probeer later opnieuw of neem contact op met beheer.')
