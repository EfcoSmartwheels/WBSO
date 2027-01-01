"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path
from django.views.generic import RedirectView
from administratie.views import urenrapport, document_download, aandachtspunten, projectdossier
from administratie.uren_invoer import uren_invoer

urlpatterns = [
    path('', RedirectView.as_view(pattern_name='admin:index', permanent=False)),
    path('admin/mijn-uren/', admin.site.admin_view(uren_invoer), name='uren-invoer'),
    path('admin/mijn-uren/<int:pk>/', admin.site.admin_view(uren_invoer), name='uren-invoer-wijzigen'),
    path('admin/projectdossier/<int:pk>/', admin.site.admin_view(projectdossier), name='projectdossier'),
    path('admin/document/<int:pk>/download/', admin.site.admin_view(document_download), name='document-download'),
    path('admin/aandachtspunten/', admin.site.admin_view(aandachtspunten), name='aandachtspunten'),
    path('admin/urenrapport/', admin.site.admin_view(urenrapport), name='urenrapport'),
    path('admin/', admin.site.urls),
]
