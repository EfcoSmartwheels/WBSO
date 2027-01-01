"""Persoonlijke ureninvoer met dezelfde toegangsregels als de administratie."""
from datetime import date, timedelta
from django import forms
from django.contrib import admin, messages
from django.contrib.admin.models import ADDITION, CHANGE, LogEntry
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.http import Http404, HttpResponseNotAllowed
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from .models import ProjectVerklaring, Uren, Wijziging


class PersoonlijkeUrenForm(forms.Form):
    datum = forms.DateField(label='Werkdatum', widget=forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date'}))
    projectverklaring = forms.ModelChoiceField(label='Project en verklaring', queryset=ProjectVerklaring.objects.none(), empty_label='Kies een project')
    uren = forms.IntegerField(label='Uren', min_value=0, max_value=24, initial=0, widget=forms.NumberInput(attrs={'inputmode': 'numeric'}))
    minuten = forms.IntegerField(label='Minuten', min_value=0, max_value=59, initial=0, widget=forms.NumberInput(attrs={'inputmode': 'numeric'}))
    werkzaamheden = forms.CharField(label='Wat heb je technisch gedaan?', widget=forms.Textarea(attrs={'rows': 4, 'placeholder': 'Beschrijf het technische werk en bijvoorbeeld het resultaat of knelpunt.'}))

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['projectverklaring'].queryset = (ProjectVerklaring.objects
            .filter(project__medewerkers=user, project__actief=True)
            .exclude(status='afgewezen').exclude(verklaring__status='afgewezen')
            .select_related('project', 'verklaring').order_by('project__naam', 'verklaring__start'))

    def clean(self):
        data = super().clean()
        if 'uren' in data and 'minuten' in data:
            total = data['uren'] * 60 + data['minuten']
            if total == 0:
                raise ValidationError('Vul een tijdsduur groter dan nul in.')
            if total > 1440:
                raise ValidationError('Een registratie mag niet langer zijn dan 24 uur.')
            data['totaal_minuten'] = total
        return data


def _monday(value):
    try:
        day = date.fromisoformat(value) if value else timezone.localdate()
        # Ruimte voor navigatie en zeven dagen; vermijd datumoverloop bij invoer via URL.
        if day.year < 2 or day.year > 9998:
            raise ValueError
        return day - timedelta(days=day.weekday())
    except (ValueError, TypeError, OverflowError):
        today = timezone.localdate()
        return today - timedelta(days=today.weekday())


def _snapshot(entry):
    return {'medewerker': entry.medewerker_id, 'projectverklaring': entry.projectverklaring_id,
            'datum': entry.datum.isoformat(), 'minuten': entry.minuten, 'werkzaamheden': entry.werkzaamheden}


def _duration(minutes):
    return f'{minutes // 60}u {minutes % 60:02d}m'


def uren_invoer(request, pk=None):
    if request.method not in ('GET', 'POST'):
        return HttpResponseNotAllowed(['GET', 'POST'])
    if not request.user.has_perm('administratie.view_uren'):
        raise PermissionDenied
    editing = pk is not None
    if editing and not request.user.has_perm('administratie.change_uren'):
        raise PermissionDenied
    if request.method == 'POST' and not request.user.has_perm('administratie.change_uren' if editing else 'administratie.add_uren'):
        raise PermissionDenied
    entry = get_object_or_404(Uren, pk=pk, medewerker=request.user) if editing else None
    week = _monday(request.POST.get('week') if request.method == 'POST' else request.GET.get('week'))
    if entry and request.method == 'GET' and not request.GET.get('week'):
        week = _monday(entry.datum.isoformat())
    default_date = min(timezone.localdate(), week + timedelta(days=6))
    if default_date < week:
        default_date = week
    initial = {'datum': default_date, 'uren': 0, 'minuten': 0}
    if entry:
        initial = {'datum': entry.datum, 'projectverklaring': entry.projectverklaring_id,
                   'uren': entry.minuten // 60, 'minuten': entry.minuten % 60,
                   'werkzaamheden': entry.werkzaamheden}
    form = PersoonlijkeUrenForm(request.POST or None, user=request.user, initial=initial)
    if request.method == 'POST' and form.is_valid():
        with transaction.atomic():
            # Opnieuw lezen binnen de transactie voorkomt dat een record van een ander wordt bewerkt.
            if editing:
                entry = get_object_or_404(Uren.objects.select_for_update(), pk=pk, medewerker=request.user)
                before = _snapshot(entry)
            else:
                entry = Uren(medewerker=request.user)
                before = None
            entry.datum = form.cleaned_data['datum']
            entry.projectverklaring = form.cleaned_data['projectverklaring']
            entry.minuten = form.cleaned_data['totaal_minuten']
            entry.werkzaamheden = form.cleaned_data['werkzaamheden']
            try:
                entry.full_clean()
            except ValidationError as exc:
                for name, errors in getattr(exc, 'message_dict', {'__all__': exc.messages}).items():
                    for error in errors:
                        form.add_error(name if name in form.fields else None, error)
            else:
                entry.save()
                Wijziging.objects.create(gebruiker=request.user, modelnaam=entry._meta.label_lower,
                    object_id=str(entry.pk), actie='wijziging' if editing else 'toegevoegd', voor=before, na=_snapshot(entry))
                LogEntry.objects.log_actions(request.user.pk, [entry], CHANGE if editing else ADDITION,
                                             change_message='Via persoonlijke ureninvoer')
                messages.success(request, 'Je uren zijn bijgewerkt.' if editing else 'Je uren zijn opgeslagen.')
                return redirect(reverse('uren-invoer') + '?week=' + _monday(entry.datum.isoformat()).isoformat())
    records = list(Uren.objects.filter(medewerker=request.user, datum__gte=week, datum__lte=week + timedelta(days=6))
                   .select_related('projectverklaring__project', 'projectverklaring__verklaring').order_by('datum', 'id'))
    days = []
    for offset in range(7):
        day = week + timedelta(days=offset)
        entries = [item for item in records if item.datum == day]
        for item in entries:
            item.duur_weergave = _duration(item.minuten)
        days.append({'datum': day, 'regels': entries, 'totaal': _duration(sum(item.minuten for item in entries))})
    context = {**admin.site.each_context(request), 'title': 'Mijn uren', 'form': form, 'editing': editing,
               'entry': entry, 'week': week, 'week_eind': week + timedelta(days=6),
               'vorige_week': week - timedelta(days=7), 'volgende_week': week + timedelta(days=7),
               'dagen': days, 'totaal': _duration(sum(item.minuten for item in records)),
               'mag_toevoegen': request.user.has_perm('administratie.add_uren'),
               'mag_wijzigen': request.user.has_perm('administratie.change_uren'),
               'heeft_projecten': form.fields['projectverklaring'].queryset.exists()}
    return render(request, 'administratie/uren_invoer.html', context)
