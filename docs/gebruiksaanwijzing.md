# WBSO-administratie gebruiken

De app staat op [wbso.smartwheels.nl](https://wbso.smartwheels.nl/). Elke medewerker heeft een eigen account nodig. De organisatie beoordeelt zelf of werkzaamheden onder de WBSO vallen en of de administratie volledig is.

## Aanmelden

1. Vul je gebruikersnaam en wachtwoord in en klik op **Continue**.
2. Selecteer bij **OTP Device** je gekoppelde apparaat **Authenticator**. Vul bij **OTP Token** de actuele zescijferige code van je authenticator-app in en klik op **Log in**. Bij “Please select a device” moet je eerst het apparaat in de keuzelijst selecteren.
3. Ben je klaar, kies rechtsboven **Afmelden**. Bewaar wachtwoorden en authenticatorcodes niet in de app of in GitHub.

Een beheerder maakt accounts aan en koppelt de authenticator zoals beschreven in [Productie en beheer](productie-en-beheer.md). Na verlies van het apparaat trekt de beheerder het oude apparaat in en wordt een nieuw apparaat persoonlijk gekoppeld.

## Verklaring en project inrichten

Een WBSO-administrateur of beheerder:

1. Voegt bij **Verklaringen** het nummer, de begin- en einddatum, de status en de keuze voor werkelijke kosten toe. Zet aanvragen die nog niet zijn toegekend op **Aangevraagd**; werk de status bij zodra de beschikking bekend is.
2. Voegt bij **Projecten** de naam, inhoud, technische knelpunten en oplossingsrichting toe. Wijs de medewerkers toe die aan het project mogen werken.
3. Koppelt bij **Projecten binnen verklaringen** het project aan de juiste verklaring en vult de projectstatus en eventueel de geraamde uren in. Een project kan aan meerdere verklaringen zijn gekoppeld.
4. Bewaart een beschikking of andere brief bij **Documenten** door deze aan de verklaring te koppelen. Verklaringsdocumenten zijn bedoeld voor administrateurs en beheerders.

Beschrijf de activiteiten en hun technische karakter zo dat je kunt uitleggen hoe zij aansluiten op de aanvraag en beschikking. Voor uren geldt de periode van de gekoppelde verklaring. Uren kunnen onder voorwaarden binnen een S&O-verklaring tussen goedgekeurde projecten worden geschoven; projectramingen in deze app zijn daarom geen wettelijke bovengrens.

## Uren, voortgang en bewijs

- Kies op de voorpagina **Uren invoeren en weekoverzicht bekijken**. Vul de werkdatum in, kies een toegewezen project en verklaring, geef de tijdsduur in **uren en minuten** op en beschrijf concreet de uitgevoerde S&O-werkzaamheden. Na opslaan verschijnt de registratie in je weekoverzicht. Met **Wijzigen** kun je je eigen registratie corrigeren; de historie blijft bewaard. Een administrateur kan uren van anderen controleren of corrigeren via **Urenregistraties**.
- Kies **Voortgangsnotities → Toevoegen** om per project en datum vast te leggen welk technisch probleem je onderzocht, wat je hebt gedaan en wat het resultaat of de volgende stap is. Je kunt notities van toegewezen projecten bekijken en je eigen notities wijzigen.
- Kies **Bewijslinks → Toevoegen** voor een GitHub-commit, pull request, Mantis-issue of andere bron. Koppel zo mogelijk de bijbehorende voortgangsnotitie en voeg een toelichting toe. Links worden niet automatisch gesynchroniseerd en zijn geen garantie dat externe bronnen bewaard blijven.
- Kies **Documenten → Toevoegen** om bewijs te bewaren. Projectleden kunnen documenten van hun toegewezen projecten downloaden. Toegestane typen: pdf, docx, xlsx, csv, txt, png en jpg; maximaal 20 MB. Een opgeslagen bestand kan niet worden vervangen of via de app worden verwijderd; voeg een nieuwe versie als nieuw document toe. De app controleert productie-uploads op bekende malware.
- Bij **Kosten en uitgaven** kan een administrateur werkelijke kosten vastleggen voor verklaringen waarvoor die methode geldt, met bedrag, S&O-percentage en onderbouwing. Bewaar ook facturen, betaalbewijzen en berekeningen. Bij het forfait is deze administratie niet voor iedereen nodig; overleg bij twijfel met je WBSO-adviseur.

Werk de uren tijdig bij. RVO vraagt onder meer een urenadministratie per medewerker, project en dag die ten minste iedere tien werkdagen wordt bijgewerkt. Registreer geen S&O-uren voor ziekte of verlof. De app heeft geen koppeling met ziekte of verlof en kan deze controle niet zelf uitvoeren.

## Rapportages en aandachtspunten

Op de voorpagina staan **Urenrapport per verklaring, project en medewerker** en **Aandachtspunten voor uren en projectvoortgang**. Het rapport kan op een periode worden gefilterd. In de lijst met uren kunnen geselecteerde registraties als CSV worden geëxporteerd.

Een administrateur kan op de projectenlijst bij **Projectdossier** een ZIP maken voor een gekozen periode, met projectinformatie, uren, voortgang, links, kosten en projectdocumenten. De export controleert de opgeslagen documenthashes. Download verklaringsdocumenten zoals beschikkingen afzonderlijk; die zitten niet in een projectdossier. Behandel exports als vertrouwelijke gegevens.

De indicator voor oudere uren telt weekdagen en houdt geen rekening met feestdagen, verlof of het werkrooster. Een groen of leeg overzicht bewijst niet dat de uren compleet zijn. Controleer ook regelmatig de projectvoortgang; RVO verlangt dat de projectadministratie binnen twee maanden na afloop van het kalenderkwartaal gereed is.

## Correcties en controle

Registraties worden via de app niet verwijderd. Wijzigingen via de beheerschermen worden vastgelegd met gebruiker, tijdstip en oude en nieuwe waarden. Een WBSO-administrateur kan de **Wijzigingshistorie** bekijken. De organisatie bewaakt zelf bewaartermijnen, juistheid van uren, documentatie en de jaarlijkse realisatiemelding.

Meer informatie: [RVO – S&O-administratie bijhouden](https://www.rvo.nl/subsidies-financiering/wbso/na-uw-aanvraag/so-administratie-bijhouden).
