#!/bin/sh
# Alleen interactief: beheerder kiest zelf een wachtwoord en koppelt OTP.
set -eu
[ "$(id -u)" = 0 ] || { echo 'Voer uit met sudo.' >&2; exit 1; }
[ -t 0 ] && [ -t 1 ] || { echo 'Een beveiligde interactieve terminal is vereist.' >&2; exit 1; }
[ "$#" = 1 ] || { echo 'Gebruik: initialiseer-beheerder.sh GEBRUIKERSNAAM' >&2; exit 1; }
export WBSO_BOOTSTRAP_USER="$1"
set -a
. /etc/wbso/wbso.env
set +a
cd /srv/wbso/app
state=$(runuser -u wbso -- /srv/wbso/venv/bin/python -c '
import os, django
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()
from django.contrib.auth import get_user_model
from django_otp.plugins.otp_totp.models import TOTPDevice
user = get_user_model().objects.get(username=os.environ["WBSO_BOOTSTRAP_USER"])
if not (user.is_active and user.is_staff and user.is_superuser):
    raise SystemExit("Dit is geen actief beheerdersaccount.")
if TOTPDevice.objects.filter(user=user, confirmed=True).exists():
    raise SystemExit("Er is al een actief OTP-apparaat; bestaande toegang wordt niet gewijzigd.")
print("otp" if user.has_usable_password() else "password")
')
if [ "$state" = password ]; then
    printf '%s\n' 'Kies nu zelf een wachtwoord voor het beheeraccount.'
    runuser --pty -u wbso -- /srv/wbso/venv/bin/python manage.py changepassword "$WBSO_BOOTSTRAP_USER"
fi
printf '%s\n' 'Koppel nu een authenticator-app. De sleutel is vertrouwelijk.'
runuser --pty -u wbso -- /srv/wbso/venv/bin/python manage.py wbso_otp "$WBSO_BOOTSTRAP_USER"
printf '%s\n' 'Klaar. Log daarna in op https://wbso.smartwheels.nl/ met een nieuwe authenticatorcode.'
