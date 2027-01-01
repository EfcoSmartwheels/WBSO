import csv
import json
from django import forms
from django.contrib import admin
from django.core.serializers.json import DjangoJSONEncoder
from django.forms.models import model_to_dict
from django.http import HttpResponse
from django.utils.html import format_html
from django.urls import reverse
from .models import Verklaring, Project, ProjectVerklaring, Uren, Voortgang, Bewijslink, Kosten, Document, Wijziging

admin.site.site_header = 'WBSO-administratie'
admin.site.site_title = 'WBSO'
admin.site.site_url = None
admin.site.index_title = 'Overzicht'

def beheerder(user):
    return user.has_perm('administratie.beheer_alle_uren')

def snapshot(obj):
    data = model_to_dict(obj, exclude=['bestand'])
    for key, value in data.items():
        if isinstance(value, list):
            data[key] = [item.pk if hasattr(item, 'pk') else item for item in value]
    if isinstance(obj, Document):
        data['bestand'] = obj.bestand.name
        data['bestandsnaam'] = obj.bestandsnaam
        data['sha256'] = obj.sha256
    return json.loads(json.dumps(data, cls=DjangoJSONEncoder))

class BewaardAdmin(admin.ModelAdmin):
    """Geen wissen via admin; wijzigingen inclusief oude waarden vastleggen."""
    def has_delete_permission(self, request, obj=None):
        return False
    def save_model(self, request, obj, form, change):
        request._wbso_before = snapshot(type(obj).objects.get(pk=obj.pk)) if change else None
        super().save_model(request, obj, form, change)
    def save_related(self, request, form, formsets, change):
        super().save_related(request, form, formsets, change)
        obj = form.instance
        Wijziging.objects.create(gebruiker=request.user, modelnaam=obj._meta.label_lower,
            object_id=str(obj.pk), actie='wijziging' if change else 'toegevoegd',
            voor=getattr(request, '_wbso_before', None), na=snapshot(obj))

class AlleenBeheerWijzigt:
    def has_add_permission(self, request):
        return beheerder(request.user) and super().has_add_permission(request)
    def has_change_permission(self, request, obj=None):
        return beheerder(request.user) and super().has_change_permission(request, obj)

@admin.register(Verklaring)
class VerklaringAdmin(AlleenBeheerWijzigt, BewaardAdmin):
    list_display = ('nummer', 'start', 'einde', 'status', 'werkelijke_kosten')
    def get_queryset(self, request):
        qs = super().get_queryset(request)
        return qs if beheerder(request.user) else qs.filter(projecten__medewerkers=request.user).distinct()
    def get_list_filter(self, request):
        return ('status', 'werkelijke_kosten') if beheerder(request.user) else ()

@admin.register(Project)
class ProjectAdmin(AlleenBeheerWijzigt, BewaardAdmin):
    list_display = ('naam', 'actief', 'dossier')
    def get_list_display(self, request):
        return self.list_display if beheerder(request.user) else ('naam', 'actief')
    @admin.display(description='Controle-export')
    def dossier(self, obj):
        return format_html('<a href="{}">Projectdossier</a>', reverse('projectdossier', args=[obj.pk]))
    search_fields = ('naam', 'omschrijving')
    filter_horizontal = ('medewerkers',)
    def get_queryset(self, request):
        qs = super().get_queryset(request)
        return qs if beheerder(request.user) else qs.filter(medewerkers=request.user)

@admin.register(ProjectVerklaring)
class ProjectVerklaringAdmin(AlleenBeheerWijzigt, BewaardAdmin):
    list_display = ('project', 'verklaring', 'status', 'geraamde_uren')
    def get_queryset(self, request):
        qs = super().get_queryset(request)
        return qs if beheerder(request.user) else qs.filter(project__medewerkers=request.user)
    def get_list_filter(self, request):
        return ('status', 'verklaring') if beheerder(request.user) else ()

@admin.action(description='Exporteer geselecteerde uren als CSV')
def export_uren(modeladmin, request, queryset):
    response = HttpResponse(content_type='text/csv; charset=utf-8')
    response['Content-Disposition'] = 'attachment; filename="wbso-uren.csv"'
    response.write('\ufeff')
    writer = csv.writer(response, delimiter=';')
    writer.writerow(['Datum', 'Medewerker', 'Verklaring', 'Project', 'Minuten', 'Werkzaamheden'])
    def safe(value):
        value = str(value)
        return "'" + value if value.lstrip().startswith(('=', '+', '-', '@', '\t', '\r')) else value
    for u in queryset.select_related('medewerker','projectverklaring__project','projectverklaring__verklaring'):
        writer.writerow([u.datum, safe(u.medewerker.get_full_name() or u.medewerker.username), safe(u.projectverklaring.verklaring.nummer), safe(u.projectverklaring.project.naam), u.minuten, safe(u.werkzaamheden)])
    return response

@admin.register(Uren)
class UrenAdmin(BewaardAdmin):
    list_display = ('datum','medewerker','projectverklaring','minuten','werkzaamheden')
    search_fields = ('werkzaamheden','medewerker__username','projectverklaring__project__naam')
    actions = [export_uren]
    def get_list_filter(self, request):
        return ('datum','projectverklaring__verklaring','projectverklaring__project','medewerker') if beheerder(request.user) else ('datum',)
    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == 'projectverklaring' and not beheerder(request.user):
            kwargs['queryset'] = ProjectVerklaring.objects.filter(project__medewerkers=request.user, project__actief=True).exclude(status='afgewezen').exclude(verklaring__status='afgewezen')
        return super().formfield_for_foreignkey(db_field, request, **kwargs)
    def get_queryset(self, request):
        qs = super().get_queryset(request)
        return qs if beheerder(request.user) else qs.filter(medewerker=request.user)
    def get_exclude(self, request, obj=None):
        return () if beheerder(request.user) else ('medewerker',)
    def save_model(self, request, obj, form, change):
        if not beheerder(request.user): obj.medewerker = request.user
        super().save_model(request, obj, form, change)

class ProjectBijdrageAdmin(BewaardAdmin):
    def get_queryset(self, request):
        qs = super().get_queryset(request)
        return qs if beheerder(request.user) else qs.filter(project__medewerkers=request.user)
    def has_change_permission(self, request, obj=None):
        if obj is not None and not beheerder(request.user) and obj.auteur_id != request.user.pk:
            return False
        return super().has_change_permission(request, obj)
    def get_exclude(self, request, obj=None):
        return () if beheerder(request.user) else ('auteur',)
    def get_list_filter(self, request):
        return ('project', 'datum') if beheerder(request.user) else ('datum',)
    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if not beheerder(request.user):
            if db_field.name == 'project':
                kwargs['queryset'] = Project.objects.filter(medewerkers=request.user, actief=True)
            elif db_field.name == 'voortgang':
                kwargs['queryset'] = Voortgang.objects.filter(project__medewerkers=request.user)
        return super().formfield_for_foreignkey(db_field, request, **kwargs)
    def save_model(self, request, obj, form, change):
        if not beheerder(request.user): obj.auteur = request.user
        super().save_model(request, obj, form, change)

@admin.register(Voortgang)
class VoortgangAdmin(ProjectBijdrageAdmin):
    list_display = ('datum','project','titel','auteur')
    search_fields = ('titel','inhoud')

@admin.register(Bewijslink)
class BewijslinkAdmin(ProjectBijdrageAdmin):
    list_display = ('datum','project','titel','soort','auteur')
    search_fields = ('titel','toelichting')

@admin.register(Kosten)
class KostenAdmin(BewaardAdmin):
    list_display = ('datum','projectverklaring','omschrijving','bedrag','wbso_aandeel')
    list_filter = ('projectverklaring__verklaring','datum')
    def has_module_permission(self, request): return beheerder(request.user) and super().has_module_permission(request)
    def has_view_permission(self, request, obj=None): return beheerder(request.user) and super().has_view_permission(request, obj)
    def has_add_permission(self, request): return beheerder(request.user) and super().has_add_permission(request)
    def has_change_permission(self, request, obj=None): return beheerder(request.user) and super().has_change_permission(request, obj)

@admin.register(Document)
class DocumentAdmin(BewaardAdmin):
    list_display = ('titel','datum','project','verklaring','auteur','download')
    search_fields = ('titel','bestandsnaam')
    readonly_fields = ('bestandsnaam','sha256','download','aangemaakt')
    def get_queryset(self, request):
        qs = super().get_queryset(request)
        return qs if beheerder(request.user) else qs.filter(project__medewerkers=request.user)
    def get_exclude(self, request, obj=None):
        excluded = [] if beheerder(request.user) else ['auteur', 'verklaring']
        if obj:
            excluded.append('bestand')
        return excluded
    def get_readonly_fields(self, request, obj=None):
        fields = list(super().get_readonly_fields(request, obj))
        return fields + (['project','verklaring'] if obj else [])
    def formfield_for_dbfield(self, db_field, request, **kwargs):
        if db_field.name == 'bestand': kwargs['widget'] = forms.FileInput
        return super().formfield_for_dbfield(db_field, request, **kwargs)
    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == 'project' and not beheerder(request.user):
            kwargs['queryset'] = Project.objects.filter(medewerkers=request.user, actief=True)
        return super().formfield_for_foreignkey(db_field, request, **kwargs)
    def has_change_permission(self, request, obj=None):
        if obj and not beheerder(request.user) and obj.auteur_id != request.user.pk: return False
        return super().has_change_permission(request, obj)
    def save_model(self, request, obj, form, change):
        if not beheerder(request.user): obj.auteur = request.user
        super().save_model(request, obj, form, change)
    @admin.display(description='Bestand')
    def download(self, obj):
        if not obj.pk: return 'Na opslaan beschikbaar'
        return format_html('<a href="{}">Download {}</a>', reverse('document-download', args=[obj.pk]), obj.bestandsnaam)

@admin.register(Wijziging)
class WijzigingAdmin(admin.ModelAdmin):
    list_display = ('tijd','gebruiker','modelnaam','object_id','actie')
    list_filter = ('modelnaam','actie','tijd')
    readonly_fields = ('tijd','gebruiker','modelnaam','object_id','actie','voor','na')
    def has_module_permission(self, request): return beheerder(request.user)
    def has_view_permission(self, request, obj=None): return beheerder(request.user)
    def has_add_permission(self, request): return False
    def has_change_permission(self, request, obj=None): return False
    def has_delete_permission(self, request, obj=None): return False
