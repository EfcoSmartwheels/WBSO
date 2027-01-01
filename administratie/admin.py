import csv
from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse
from .models import Verklaring, Project, ProjectVerklaring, Uren, Voortgang, Bewijslink, Kosten

admin.site.site_header = 'WBSO-administratie'
admin.site.site_title = 'WBSO'
admin.site.index_title = 'Overzicht'

@admin.register(Verklaring)
class VerklaringAdmin(admin.ModelAdmin):
    list_display = ('nummer', 'start', 'einde', 'status', 'werkelijke_kosten')
    list_filter = ('status', 'werkelijke_kosten')

@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ('naam', 'actief')
    search_fields = ('naam', 'omschrijving')
    filter_horizontal = ('medewerkers',)

@admin.register(ProjectVerklaring)
class ProjectVerklaringAdmin(admin.ModelAdmin):
    list_display = ('project', 'verklaring', 'status', 'geraamde_uren')
    list_filter = ('status', 'verklaring')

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
class UrenAdmin(admin.ModelAdmin):
    list_display = ('datum','medewerker','projectverklaring','minuten','werkzaamheden')
    list_filter = ('datum','projectverklaring__verklaring','projectverklaring__project','medewerker')
    def get_list_filter(self, request):
        return self.list_filter if request.user.has_perm('administratie.beheer_alle_uren') else ('datum',)
    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == 'projectverklaring' and not request.user.has_perm('administratie.beheer_alle_uren'):
            kwargs['queryset'] = ProjectVerklaring.objects.filter(project__medewerkers=request.user, project__actief=True).exclude(status='afgewezen').exclude(verklaring__status='afgewezen')
        return super().formfield_for_foreignkey(db_field, request, **kwargs)
    def has_delete_permission(self, request, obj=None):
        return request.user.has_perm('administratie.beheer_alle_uren') and super().has_delete_permission(request, obj)
    search_fields = ('werkzaamheden','medewerker__username','projectverklaring__project__naam')
    actions = [export_uren]
    def get_queryset(self, request):
        qs = super().get_queryset(request)
        return qs if request.user.has_perm('administratie.beheer_alle_uren') else qs.filter(medewerker=request.user)
    def get_exclude(self, request, obj=None):
        return () if request.user.has_perm('administratie.beheer_alle_uren') else ('medewerker',)
    def save_model(self, request, obj, form, change):
        if not request.user.has_perm('administratie.beheer_alle_uren'): obj.medewerker = request.user
        super().save_model(request, obj, form, change)

@admin.register(Voortgang)
class VoortgangAdmin(admin.ModelAdmin):
    list_display = ('datum','project','titel','auteur')
    list_filter = ('project','datum')
    search_fields = ('titel','inhoud')

@admin.register(Bewijslink)
class BewijslinkAdmin(admin.ModelAdmin):
    list_display = ('datum','project','titel','soort','auteur')
    list_filter = ('project','soort')
    search_fields = ('titel','toelichting')

@admin.register(Kosten)
class KostenAdmin(admin.ModelAdmin):
    list_display = ('datum','projectverklaring','omschrijving','bedrag','wbso_aandeel')
    list_filter = ('projectverklaring__verklaring','datum')
