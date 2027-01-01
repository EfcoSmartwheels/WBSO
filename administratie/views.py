from django import forms
from django.contrib import admin
from django.core.exceptions import PermissionDenied
from django.db.models import Sum
from django.shortcuts import render
from .models import Uren

class PeriodeForm(forms.Form):
    start = forms.DateField(required=False, widget=forms.DateInput(attrs={'type':'date'}), label='Vanaf')
    einde = forms.DateField(required=False, widget=forms.DateInput(attrs={'type':'date'}), label='Tot en met')
    def clean(self):
        data = super().clean()
        if data.get('start') and data.get('einde') and data['start'] > data['einde']:
            raise forms.ValidationError('De einddatum ligt voor de startdatum.')
        return data

def urenrapport(request):
    if not request.user.has_perm('administratie.view_uren'):
        raise PermissionDenied
    form = PeriodeForm(request.GET or None)
    qs = Uren.objects.all()
    if not request.user.has_perm('administratie.beheer_alle_uren'):
        qs = qs.filter(medewerker=request.user)
    if form.is_valid():
        if form.cleaned_data['start']:
            qs = qs.filter(datum__gte=form.cleaned_data['start'])
        if form.cleaned_data['einde']:
            qs = qs.filter(datum__lte=form.cleaned_data['einde'])
    elif request.GET:
        qs = qs.none()
    groepen = qs.values('projectverklaring__verklaring__nummer','projectverklaring__project__naam','medewerker__username').annotate(minuten=Sum('minuten')).order_by('projectverklaring__verklaring__nummer','projectverklaring__project__naam','medewerker__username')
    return render(request, 'administratie/urenrapport.html', {**admin.site.each_context(request), 'title':'Urenrapport', 'form':form, 'groepen':groepen, 'totaal':qs.aggregate(totaal=Sum('minuten'))['totaal'] or 0})


def document_download(request, pk):
    from django.http import FileResponse, Http404
    from django.shortcuts import get_object_or_404
    from .models import Document
    if not request.user.has_perm('administratie.view_document'):
        raise PermissionDenied
    qs = Document.objects.all()
    if not request.user.has_perm('administratie.beheer_alle_uren'):
        qs = qs.filter(project__medewerkers=request.user)
    document = get_object_or_404(qs, pk=pk)
    try:
        handle = document.bestand.open('rb')
    except FileNotFoundError as exc:
        raise Http404('Bestand niet gevonden') from exc
    response = FileResponse(handle, as_attachment=True, filename=document.bestandsnaam, content_type='application/octet-stream')
    response['X-Content-Type-Options'] = 'nosniff'
    response['Cache-Control'] = 'private, no-store'
    return response


def aandachtspunten(request):
    from datetime import timedelta
    from django.utils import timezone
    from .models import Project, Voortgang
    if not request.user.has_perm('administratie.view_uren'):
        raise PermissionDenied
    vandaag = timezone.localdate()
    laatste = Uren.objects.filter(medewerker=request.user).order_by('-datum').first()
    dagen = 0
    if laatste:
        d = laatste.datum
        while d < vandaag:
            d += timedelta(days=1)
            if d.weekday() < 5:
                dagen += 1
    projecten = Project.objects.filter(medewerkers=request.user, actief=True).order_by('naam') if request.user.has_perm('administratie.view_voortgang') else Project.objects.none()
    informatie = [{'naam': p.naam, 'laatste': Voortgang.objects.filter(project=p).order_by('-datum').first()} for p in projecten]
    return render(request, 'administratie/aandachtspunten.html', {**admin.site.each_context(request), 'title':'Aandachtspunten',
        'laatste': laatste, 'dagen': dagen, 'projecten': informatie})


def projectdossier(request, pk):
    import csv
    import io
    import hashlib
    import tempfile
    import zipfile
    from django.http import FileResponse, Http404
    from django.shortcuts import get_object_or_404
    from django.utils import timezone
    from .models import Project, Uren, Voortgang, Bewijslink, Document, Kosten, ProjectVerklaring
    required = ('beheer_alle_uren', 'view_project', 'view_uren', 'view_voortgang', 'view_bewijslink', 'view_document', 'view_kosten')
    if not all(request.user.has_perm('administratie.' + p) for p in required):
        raise PermissionDenied
    project = get_object_or_404(Project, pk=pk)
    year = timezone.localdate().year
    form = PeriodeForm(request.GET or {'start': f'{year}-01-01', 'einde': f'{year}-12-31'})
    if 'download' not in request.GET or not form.is_valid():
        return render(request, 'administratie/projectdossier.html', {**admin.site.each_context(request), 'title':'Projectdossier', 'project':project, 'form':form})
    start, einde = form.cleaned_data['start'], form.cleaned_data['einde']
    if not start or not einde:
        form.add_error(None, 'Kies een begin- en einddatum voor het dossier.')
        return render(request, 'administratie/projectdossier.html', {**admin.site.each_context(request), 'title':'Projectdossier', 'project':project, 'form':form})
    def safe(value):
        value = '' if value is None else str(value)
        return "'" + value if value.lstrip().startswith(('=', '+', '-', '@', '\t', '\r')) else value
    def csv_bytes(headers, rows):
        output = io.StringIO(newline='')
        writer = csv.writer(output, delimiter=';')
        writer.writerow(headers)
        for row in rows:
            writer.writerow([safe(v) for v in row])
        return ('\ufeff' + output.getvalue()).encode('utf-8')
    tmp = tempfile.TemporaryFile()
    try:
        with zipfile.ZipFile(tmp, 'w', compression=zipfile.ZIP_DEFLATED) as z:
            z.writestr('project.csv', csv_bytes(['Project','Omschrijving','Technisch knelpunt','Oplossingsrichting','Periode vanaf','Periode t/m'],
                [[project.naam,project.omschrijving,project.technisch_knelpunt,project.oplossingsrichting,start,einde]]))
            links = ProjectVerklaring.objects.filter(project=project, verklaring__start__lte=einde, verklaring__einde__gte=start).select_related('verklaring')
            z.writestr('verklaringen.csv', csv_bytes(['Verklaring','Van','Tot','Status verklaring','Status project','Geraamde uren','Werkelijke kosten'],
                [[v.verklaring.nummer,v.verklaring.start,v.verklaring.einde,v.verklaring.get_status_display(),v.get_status_display(),v.geraamde_uren,v.verklaring.werkelijke_kosten] for v in links]))
            hours = Uren.objects.filter(projectverklaring__project=project, datum__range=(start,einde)).select_related('medewerker','projectverklaring__verklaring').order_by('datum')
            z.writestr('uren.csv', csv_bytes(['Datum','Medewerker','Verklaring','Minuten','Werkzaamheden'],
                [[u.datum,u.medewerker.get_full_name() or u.medewerker.username,u.projectverklaring.verklaring.nummer,u.minuten,u.werkzaamheden] for u in hours]))
            progress = Voortgang.objects.filter(project=project, datum__range=(start,einde)).select_related('auteur').order_by('datum')
            z.writestr('voortgang.csv', csv_bytes(['Datum','Auteur','Titel','Inhoud'], [[v.datum,v.auteur.get_full_name() or v.auteur.username,v.titel,v.inhoud] for v in progress]))
            evidence = Bewijslink.objects.filter(project=project, datum__range=(start,einde)).select_related('auteur').order_by('datum')
            z.writestr('bewijslinks.csv', csv_bytes(['Datum','Auteur','Titel','Soort','URL','Toelichting'], [[v.datum,v.auteur.get_full_name() or v.auteur.username,v.titel,v.get_soort_display(),v.url,v.toelichting] for v in evidence]))
            costs = Kosten.objects.filter(projectverklaring__project=project, datum__range=(start,einde)).select_related('projectverklaring__verklaring').order_by('datum')
            z.writestr('kosten.csv', csv_bytes(['Datum','Verklaring','Omschrijving','Bedrag','S&O aandeel procent','Onderbouwing'], [[v.datum,v.projectverklaring.verklaring.nummer,v.omschrijving,v.bedrag,v.wbso_aandeel,v.onderbouwing] for v in costs]))
            docs = Document.objects.filter(project=project, datum__range=(start,einde)).select_related('auteur').order_by('datum')
            rows = []
            for doc in docs:
                file_path = f'documenten/{doc.pk}'
                try:
                    digest = hashlib.sha256()
                    with doc.bestand.open('rb') as source, z.open(file_path, 'w') as destination:
                        while chunk := source.read(1024 * 1024):
                            digest.update(chunk)
                            destination.write(chunk)
                    if digest.hexdigest() != doc.sha256:
                        raise Http404(f'Bewijsbestand {doc.pk} wijkt af van de opgeslagen controlewaarde; dossier niet aangemaakt.')
                except FileNotFoundError as exc:
                    raise Http404(f'Bewijsbestand {doc.pk} ontbreekt; dossier niet aangemaakt.') from exc
                rows.append([doc.datum,doc.auteur.get_full_name() or doc.auteur.username,doc.titel,doc.bestandsnaam,doc.sha256,file_path])
            z.writestr('documenten.csv', csv_bytes(['Datum','Auteur','Titel','Oorspronkelijke naam','SHA-256','Bestand in archief'], rows))
            z.writestr('LEESMIJ.txt', 'Dossier bevat documenten die direct aan dit project zijn gekoppeld. Beschikkingen bij verklaringen moeten afzonderlijk worden gedownload. Uren, voortgang, links, kosten en projectdocumenten zijn gefilterd op de gekozen datum.\n')
        tmp.seek(0)
        response = FileResponse(tmp, as_attachment=True, filename=f'wbso-project-{project.pk}-{start}-{einde}.zip', content_type='application/zip')
        response['Cache-Control'] = 'private, no-store'
        return response
    except BaseException:
        tmp.close()
        raise
