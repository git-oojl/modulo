from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError, connection


class Command(BaseCommand):
    help = "Verifica que el instalador apunte a la base local de demostración."

    def handle(self, *args, **options):
        database = connection.settings_dict
        if not (
            settings.DEBUG
            and database["ENGINE"] == "django.db.backends.postgresql"
            and database["HOST"] in {"localhost", "127.0.0.1", "::1"}
            and str(database["PORT"]) == "5432"
            and database["NAME"] == "modulo"
            and database["USER"] == "modulo"
        ):
            raise CommandError(
                "La opción de semilla requiere DEBUG y PostgreSQL local de Compose "
                "(base y usuario modulo, puerto 5432). Revisa backend/.env y las "
                "variables del proceso; no se modificó la base."
            )
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT current_database(), current_user")
                actual_database, actual_user = cursor.fetchone()
        except DatabaseError as error:
            raise CommandError(
                "No se pudo conectar a PostgreSQL con la configuración efectiva. "
                "Revisa backend/.env, la contraseña, el puerto y el volumen existente."
            ) from error
        if (actual_database, actual_user) != ("modulo", "modulo"):
            raise CommandError("La conexión no apunta a la base local de demostración esperada.")
        self.stdout.write(self.style.SUCCESS("Destino local de PostgreSQL verificado."))
