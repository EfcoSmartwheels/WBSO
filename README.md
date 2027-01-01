# WBSO-administratie

Een Django-app voor verklaringen, projecten, S&O-uren, projectvoortgang, bewijslinks, documenten en werkelijke kosten. Medewerkers melden zich aan met een eigen gebruikersnaam en wachtwoord; in productie is ook een authenticatorcode verplicht. De app ondersteunt de administratie, maar beoordeelt niet zelfstandig of werkzaamheden WBSO-kwalificeren of dat de administratie volledig is.

**Status:** de app draait op de productie-VPS via HTTPS. Het eerste beheeraccount is met authenticator aangemeld; projectgegevens en medewerkersaccounts moeten door de organisatie worden ingericht. Een afgeschermde VPS-test met een aparte database controleerde de gebruikersstromen en echte bestandscontrole. De lokale database op de mini is geen productiedatabase. Zie de [gebruiksaanwijzing](docs/gebruiksaanwijzing.md) en [productie en beheer](docs/productie-en-beheer.md).

## Functionaliteit

- Verklaringen, projectdeelname en betrokken medewerkers, inclusief aangevraagd/toegekend/afgewezen.
- Een persoonlijke urenpagina met invoer in uren en minuten, weekoverzicht en correcties. Eigen uren worden per medewerker, project, verklaring en dag opgeslagen; de datum moet binnen de verklaring vallen. Uren van anderen zijn alleen zichtbaar met het beheerrecht. Medewerkers kunnen alleen uren boeken op actieve toegewezen projecten.
- Projectgebonden voortgang en links naar GitHub, Mantis en andere bronnen. Gebruikers kunnen bijdragen van hun toegewezen projecten bekijken en hun eigen bijdragen wijzigen.
- Documenten van maximaal 20 MB: pdf, docx, xlsx, csv, txt, png en jpg. Bestanden staan buiten de webroot en downloaden alleen na rechtencontrole. Een verklaringdocument is voor administrateurs. Documentbestanden kunnen na opslaan niet via de app worden vervangen of verwijderd. Bij productie-uploads moet ClamAV bereikbaar zijn; als de controle faalt wordt de upload geweigerd.
- Urenrapport met periodefilter, CSV-export, projectdossier (ZIP) voor administrateurs en aandachtspunten voor uren en projectvoortgang. Een dossier bevat projectdocumenten, niet de afzonderlijk aan een verklaring gekoppelde beschikkingen.
- Beperkte rollen en wijzigingshistorie met oude en nieuwe waarden voor gegevens die via de app zijn ingevoerd. Verwijderen van WBSO-registraties is via de app uitgeschakeld. Technisch beheerders met database-/servertoegang kunnen gegevens alsnog wijzigen; de historie is geen fraudebestendig extern logboek.
- Een indicator voor oudere uren berekent weekdagen, geen feestdagen, verlof of verwachte werkdagen. Geen melding betekent niet dat alle uren zijn ingevoerd. RVO vraagt onder meer een urenadministratie per medewerker/project/dag die ten minste iedere tien werkdagen wordt bijgewerkt, plus voortgangs- en waar nodig kostenadministratie. Zie [RVO](https://www.rvo.nl/subsidies-financiering/wbso/na-uw-aanvraag/so-administratie-bijhouden).

## Lokaal ontwikkelen

Vereist: Python 3.12 of nieuwer, Git en toegang tot de Python-package-index.

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
export WBSO_ENV=development WBSO_DEBUG=1
python manage.py migrate
python manage.py wbso_rollen
python manage.py createsuperuser
python manage.py runserver 127.0.0.1:8000
```

Open http://127.0.0.1:8000/admin/. Ontwikkeling gebruikt SQLite en slaat bestanden op in `private_data/`; die staan in `.gitignore`. De testomgeving vereist geen OTP en scanner. Zet de ontwikkelserver niet op het netwerk open en gebruik er geen echte persoonsgegevens. Voor ontwikkeling kan de beheerder gebruikers via Django-beheer maken. Zet `staff status` aan, koppel een WBSO-groep en wijs de medewerker toe aan de betreffende projecten.

```sh
python manage.py test
python manage.py makemigrations --check --dry-run
python scripts/test_offsite_backup.py
python scripts/test_vps_monitor_bridge.py
```

## Rollen

`wbso_rollen` maakt twee groepen en herstelt hun rechten: **WBSO medewerker** (eigen uren en bijdragen binnen toegewezen projecten) en **WBSO administrateur** (alle uren, projecten, verklaringen, kosten en controle-export). Een superuser beheert accounts en OTP-apparaten. Geef rechten op gebruikers, groepen of OTP-apparaten niet aan gewone medewerkers: daarmee kunnen rechten en aanmelding worden beïnvloed.

## Bronnen en grenzen

- [RVO: S&O-administratie bijhouden](https://www.rvo.nl/subsidies-financiering/wbso/na-uw-aanvraag/so-administratie-bijhouden)
- [RVO: WBSO](https://www.rvo.nl/subsidies-financiering/wbso)
- Links naar GitHub en Mantis zijn handmatig; er worden geen commits of issues automatisch gesynchroniseerd.
- Ziekte/verlof en exacte actualiteit van uren worden niet automatisch gecontroleerd. De organisatie bewaakt onderbouwing, bewaartermijn, kwartaalafsluiting en realisatiemelding zelf.
