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
        if self.projectverklaring_id and not self.projectverklaring.verklaring.werkelijke_kosten: raise ValidationError('Deze verklaring is niet ingesteld op werkelijke kosten.')
    def __str__(self): return self.omschrijving
