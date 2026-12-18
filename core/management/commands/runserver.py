from django.core.management.commands.runserver import Command as RunserverCommand
from django.db import OperationalError as DjangoOperationalError


def _is_db_offline_error(exc):
    """
    Return True if the exception (or its cause) is a MySQL 'can't connect'
    error (codes 2002 / 2003).  Django wraps MySQLdb.OperationalError inside
    django.db.utils.OperationalError, so we check both the top-level args and
    the __cause__ chain.
    """
    DB_OFFLINE_CODES = (2002, 2003)

    def _code(e):
        args = getattr(e, 'args', ())
        if args and isinstance(args[0], int):
            return args[0]
        return None

    # Walk the __cause__ / __context__ chain
    seen = set()
    e = exc
    while e is not None and id(e) not in seen:
        seen.add(id(e))
        if _code(e) in DB_OFFLINE_CODES:
            return True
        e = getattr(e, '__cause__', None) or getattr(e, '__context__', None)

    return False


class Command(RunserverCommand):
    """
    Custom runserver that suppresses the DB connection error during startup
    (e.g. when MySQL / XAMPP is not running).  The server still starts and
    the DatabaseOfflineMiddleware will handle individual requests gracefully.
    """

    def check_migrations(self):
        try:
            super().check_migrations()
        except Exception as e:
            if _is_db_offline_error(e):
                self.stdout.write(
                    self.style.WARNING(
                        "\n⚠  WARNING: Cannot connect to MySQL. "
                        "The server will start anyway — pages will show the "
                        "'Database Offline' screen until MySQL is running.\n"
                    )
                )
            else:
                raise

