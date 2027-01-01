import ipaddress
from django.conf import settings

def client_ip(request):
    # Productie draait uitsluitend achter een vertrouwde reverse proxy die
    # X-Real-IP zelf overschrijft. Directe toegang tot gunicorn is verboden.
    raw = request.META.get('HTTP_X_REAL_IP', '') if settings.PRODUCTION else request.META.get('REMOTE_ADDR', '')
    try:
        return str(ipaddress.ip_address(raw))
    except ValueError:
        return None
