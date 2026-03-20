import pytest
from django.conf import settings
from django.core.management import call_command
from django.db import connection


@pytest.fixture(scope='session')
def django_db_setup():
    settings.DATABASES['default'] = {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': ':memory:',
        'ATOMIC_REQUESTS': False,
    }


@pytest.fixture(scope='session', autouse=True)
def setup_database(django_db_setup, django_db_blocker):
    with django_db_blocker.unblock():
        call_command('migrate', '--run-syncdb', verbosity=0)
