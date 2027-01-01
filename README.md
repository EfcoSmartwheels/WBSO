# WBSO-administratie — eerste ontwikkelversie

Deze eerste versie is bedoeld voor lokale ontwikkeling en beoordeling. Er zijn Django-beheerschermen voor verklaringen, projecten, uren, voortgang, bewijslinks en werkelijke kosten. Uren kunnen als CSV worden geëxporteerd. Het urenrapport telt minuten op per verklaring, project en medewerker, en kan op datumbereik worden gefilterd. De applicatie is nog niet productierijp: er is geen uitgebreid dashboard, geen volledige projectautorisatie, geen documentopslag, geen automatische waarschuwing voor de tienwerkdagentermijn, geen uitgewerkt bewaarbeleid of geteste back-up en geen HTTPS-inrichting. Controleer en vul de administratie zelf aan; de app garandeert geen WBSO-conformiteit.

## Lokaal starten

Vereist: Python 3 en toegang tot de package-index.

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
export WBSO_DEBUG=1
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver 127.0.0.1:8000
```

Open http://127.0.0.1:8000/admin/. Maak gebruikers via Gebruikers en geef hen `is_staff` en alleen de benodigde rechten. Een medewerker met de rechten `view_uren`, `add_uren` en `change_uren` ziet en wijzigt alleen eigen uren en kan deze alleen aan toegewezen actieve projecten koppelen. Wijs medewerkers daarom bij het project toe. Medewerkers kunnen geen uren verwijderen; correcties worden in de beheergeschiedenis vastgelegd. De afzonderlijke permissie `beheer_alle_uren` geeft toegang tot uren van alle medewerkers. Projecten en verklaringen hebben nog geen autorisatie per project: geef deze rechten alleen aan vertrouwde gebruikers. Gebruik de ingebouwde Django-adminhistorie voor wijzigingen via de beheerschermen. Gebruikersbeheer is aan beheerders voorbehouden. Het recht om gebruikersrechten te wijzigen kan privilege-escalatie mogelijk maken en hoort alleen bij volledig vertrouwde beheerders.

De sqlite-database wordt lokaal aangemaakt en staat in .gitignore. Kopieer deze alleen via een consistente SQLite-back-up en test herstel; bewaar geen bedrijfsgegevens in Git. De lokale ontwikkelinstellingen zijn niet geschikt om op het netwerk te publiceren. Zet de app niet open voor anderen voordat instellingen, aparte secret key, HTTPS, sessiebeveiliging, back-ups, toegangsbeleid en beheer zijn ingericht en getest. Het verbinden van GitHub en Mantis bestaat nu uit handmatige links; er worden geen gegevens uit die systemen opgehaald.

## Tests

```sh
python manage.py test
```

Bron eisen: https://www.rvo.nl/subsidies-financiering/wbso/na-uw-aanvraag/so-administratie-bijhouden
