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
