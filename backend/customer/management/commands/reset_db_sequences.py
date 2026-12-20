from io import StringIO

from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import connection


class Command(BaseCommand):
    help = "Reset PostgreSQL primary-key sequences so inserts never collide with existing rows."

    def handle(self, *args, **options):
        if connection.vendor != "postgresql":
            self.stdout.write(
                f"Skipping sequence reset (database backend is {connection.vendor})."
            )
            return

        buf = StringIO()
        call_command(
            "sqlsequencereset",
            "customer",
            "api",
            "manager",
            "auth",
            stdout=buf,
            no_color=True,
        )
        sql = buf.getvalue().strip()
        if not sql:
            self.stdout.write("No sequences to reset.")
            return

        with connection.cursor() as cursor:
            for stmt in sql.splitlines():
                stmt = stmt.strip()
                if stmt:
                    cursor.execute(stmt)
        self.stdout.write(self.style.SUCCESS("PostgreSQL sequences synchronized."))
