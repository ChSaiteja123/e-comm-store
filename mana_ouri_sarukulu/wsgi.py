import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "mana_ouri_sarukulu.settings")

application = get_wsgi_application()
