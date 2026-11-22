"""
ASGI config for config project.

It exposes the ASGI callable as a module-level variable named ``application``.

For more information on this file, see
https://docs.djangoproject.com/en/6.0/howto/deployment/asgi/
"""

import os

from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

# Doit être créé avant d'importer le routage Channels
django_asgi_app = get_asgi_application()

from channels.routing import ProtocolTypeRouter  

application = ProtocolTypeRouter({
    "http": django_asgi_app,
})
