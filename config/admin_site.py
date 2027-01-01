from django.conf import settings
from django.contrib.admin.sites import AdminSite
from django.contrib.admin.forms import AdminAuthenticationForm
from django_otp.admin import OTPAdminSite

class WbsoAdminSite(OTPAdminSite):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not settings.PRODUCTION:
            self.login_form = AdminAuthenticationForm
            self.login_template = None

    def has_permission(self, request):
        if settings.PRODUCTION:
            return super().has_permission(request)
        return AdminSite.has_permission(self, request)
