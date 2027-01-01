from django.contrib.admin.apps import AdminConfig

class WbsoAdminConfig(AdminConfig):
    default_site = 'config.admin_site.WbsoAdminSite'
