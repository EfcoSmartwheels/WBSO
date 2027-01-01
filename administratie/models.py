from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, MaxValueValidator, URLValidator
from django.db import models

class Verklaring(models.Model):
    nummer = models.CharField(max_length=100, unique=True)
    start = models.DateField()
    einde = models.DateField()
    status = models.CharField(max_length=20, choices=[('aangevraagd','Aangevraagd'),('toegekend','Toegekend'),('afgewezen','Afgewezen')], default='aangevraagd')
    werkelijke_kosten = models.BooleanField(default=False)
    toelichting = models.TextField(blank=True)
    class Meta:
        verbose_name_plural = 'verklaringen'
    def clean(self):
        if self.start and self.einde and self.einde < self.start: raise ValidationError('De einddatum ligt voor de startdatum.')
    def __str__(self): return self.nummer

class Project(models.Model):
    naam = models.CharField(max_length=200)
    omschrijving = models.TextField()
    technisch_knelpunt = models.TextField(blank=True)
    oplossingsrichting = models.TextField(blank=True)
    actief = models.BooleanField(default=True)
    medewerkers = models.ManyToManyField(settings.AUTH_USER_MODEL, blank=True, related_name='wbso_projecten')
    verklaringen = models.ManyToManyField(Verklaring, through='ProjectVerklaring', related_name='projecten')
    class Meta:
        verbose_name_plural = 'projecten'
    def __str__(self): return self.naam

class ProjectVerklaring(models.Model):
    project = models.ForeignKey(Project, on_delete=models.PROTECT)
    verklaring = models.ForeignKey(Verklaring, on_delete=models.PROTECT)
    status = models.CharField(max_length=20, choices=[('aangevraagd','Aangevraagd'),('toegekend','Toegekend'),('afgewezen','Afgewezen')], default='aangevraagd')
    geraamde_uren = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    class Meta:
        verbose_name = 'project binnen verklaring'
        verbose_name_plural = 'projecten binnen verklaringen'
        constraints = [models.UniqueConstraint(fields=['project','verklaring'], name='uniek_project_verklaring')]
    def __str__(self): return f'{self.project} — {self.verklaring} ({self.get_status_display()})'

class Uren(models.Model):
    medewerker = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    projectverklaring = models.ForeignKey(ProjectVerklaring, on_delete=models.PROTECT, verbose_name='project en verklaring')
    datum = models.DateField()
    minuten = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(1440)], help_text='Duur in minuten.')
    werkzaamheden = models.TextField(help_text='Beschrijf de uitgevoerde S&O-werkzaamheden.')
    class Meta:
        verbose_name = 'urenregistratie'
        permissions = [('beheer_alle_uren', 'Kan uren van alle medewerkers beheren')]
        verbose_name_plural = 'urenregistraties'
        ordering = ['-datum','-id']
    def clean(self):
        from django.utils import timezone
        if self.datum and self.datum > timezone.localdate(): raise ValidationError({'datum':'Een datum in de toekomst is niet toegestaan.'})
        if self.projectverklaring_id and self.datum:
            v = self.projectverklaring.verklaring
            if not v.start <= self.datum <= v.einde: raise ValidationError({'datum':'De datum valt buiten de verklaring.'})
            if self.projectverklaring.status == 'afgewezen' or v.status == 'afgewezen': raise ValidationError('Dit project of deze verklaring is afgewezen.')
    def __str__(self): return f'{self.datum}: {self.medewerker} — {self.minuten} min'

class Voortgang(models.Model):
    project = models.ForeignKey(Project, on_delete=models.PROTECT)
    auteur = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    datum = models.DateField()
    titel = models.CharField(max_length=200)
    inhoud = models.TextField()
    class Meta:
        verbose_name = 'voortgangsnotitie'
        verbose_name_plural = 'voortgangsnotities'
    def __str__(self): return self.titel

class Bewijslink(models.Model):
    project = models.ForeignKey(Project, on_delete=models.PROTECT)
    voortgang = models.ForeignKey(Voortgang, on_delete=models.PROTECT, null=True, blank=True)
    titel = models.CharField(max_length=200)
    soort = models.CharField(max_length=20, choices=[('github','GitHub'),('mantis','Mantis'),('overig','Overig')])
    url = models.URLField(validators=[URLValidator(schemes=['http','https'])])
    datum = models.DateField()
    auteur = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    toelichting = models.TextField(blank=True)
    class Meta:
        verbose_name_plural = 'bewijslinks'
    def clean(self):
        if self.voortgang_id and self.project_id and self.voortgang.project_id != self.project_id: raise ValidationError('De voortgangsnotitie hoort bij een ander project.')
    def __str__(self): return self.titel

class Kosten(models.Model):
    projectverklaring = models.ForeignKey(ProjectVerklaring, on_delete=models.PROTECT)
    datum = models.DateField()
    omschrijving = models.CharField(max_length=255)
    bedrag = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(0)])
    wbso_aandeel = models.DecimalField(max_digits=5, decimal_places=2, validators=[MinValueValidator(0), MaxValueValidator(100)], help_text='Percentage')
    onderbouwing = models.TextField(help_text='Berekening en verwijzing naar factuur en betaalbewijs.')
    class Meta: verbose_name_plural = 'kosten en uitgaven'
    def clean(self):
        if self.projectverklaring_id:
            verklaring = self.projectverklaring.verklaring
            if not verklaring.werkelijke_kosten:
                raise ValidationError('Deze verklaring is niet ingesteld op werkelijke kosten.')
            if self.datum and not verklaring.start <= self.datum <= verklaring.einde:
                raise ValidationError({'datum': 'De datum valt buiten de verklaring.'})
    def __str__(self): return self.omschrijving

# Bestanden staan buiten de statische bestanden en worden alleen via de
# geautoriseerde downloadweergave verstrekt.
import hashlib
import uuid
from pathlib import Path
from django.core.files.storage import FileSystemStorage
from django.utils.deconstruct import deconstructible

@deconstructible
class PrivateStorage(FileSystemStorage):
    def __init__(self):
        super().__init__(base_url=None)
    @property
    def base_location(self):
        return str(settings.PRIVATE_ROOT)
    @property
    def location(self):
        return str(Path(self.base_location).absolute())
    def url(self, name):
        raise ValueError('Privébestanden hebben geen openbare URL.')

def private_name(instance, filename):
    return 'documenten/' + uuid.uuid4().hex

def validate_document(file):
    allowed = {'.pdf', '.docx', '.xlsx', '.csv', '.txt', '.png', '.jpg', '.jpeg'}
    if Path(file.name).suffix.lower() not in allowed:
        raise ValidationError('Toegestane bestandstypen: pdf, docx, xlsx, csv, txt, png en jpg.')
    if file.size > 20 * 1024 * 1024:
        raise ValidationError('Het bestand mag maximaal 20 MB groot zijn.')
    if settings.PRODUCTION:
        from .scan import scan_upload
        scan_upload(file)

class Document(models.Model):
    titel = models.CharField(max_length=200)
    project = models.ForeignKey(Project, on_delete=models.PROTECT, null=True, blank=True)
    verklaring = models.ForeignKey(Verklaring, on_delete=models.PROTECT, null=True, blank=True)
    datum = models.DateField()
    auteur = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    bestand = models.FileField(storage=PrivateStorage(), upload_to=private_name, validators=[validate_document], max_length=255)
    bestandsnaam = models.CharField(max_length=255, editable=False)
    sha256 = models.CharField(max_length=64, editable=False)
    aangemaakt = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ['-datum', '-pk']
        verbose_name = 'document'
        verbose_name_plural = 'documenten'
    def clean(self):
        if bool(self.project_id) == bool(self.verklaring_id):
            raise ValidationError('Koppel een document aan precies één project of één verklaring.')
    def save(self, *args, **kwargs):
        if not self.pk and self.bestand:
            self.bestandsnaam = Path(self.bestand.name).name[:255]
            digest = hashlib.sha256()
            for chunk in self.bestand.chunks(): digest.update(chunk)
            self.bestand.seek(0)
            self.sha256 = digest.hexdigest()
        super().save(*args, **kwargs)
    def __str__(self): return self.titel

class Wijziging(models.Model):
    tijd = models.DateTimeField(auto_now_add=True)
    gebruiker = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT)
    modelnaam = models.CharField(max_length=80)
    object_id = models.CharField(max_length=80)
    actie = models.CharField(max_length=30)
    voor = models.JSONField(null=True, blank=True)
    na = models.JSONField(null=True, blank=True)
    class Meta:
        verbose_name_plural = 'wijzigingshistorie'
        ordering = ['-tijd', '-id']
    def __str__(self): return f'{self.tijd}: {self.modelnaam} {self.object_id} ({self.actie})'
