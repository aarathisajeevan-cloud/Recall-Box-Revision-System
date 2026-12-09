from django.apps import AppConfig
from django.db.backends.signals import connection_created


def _configure_sqlite(sender, connection, **kwargs):
    if connection.vendor == 'sqlite':
        with connection.cursor() as cursor:
            cursor.execute('PRAGMA journal_mode=WAL;')
            cursor.execute('PRAGMA foreign_keys=ON;')


class RevisionApiConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'revision_api'

    def ready(self):
        connection_created.connect(_configure_sqlite, dispatch_uid='revision_api_sqlite_wal')
