"""python manage.py run_checks          # one run over the due monitors
python manage.py run_checks --loop   # keeps running, one run every --every seconds (Ctrl+C to stop)
"""
import time

from dependency_injector.wiring import Provide, inject
from django.core.management.base import BaseCommand

from config.container import Container
from monitoring.services import CheckService


class Command(BaseCommand):
    help = "Verifică monitoarele scadente și consumă credite pentru fiecare verificare."

    def add_arguments(self, parser):
        parser.add_argument("--loop", action="store_true", help="Rulează continuu.")
        parser.add_argument("--every", type=int, default=30, help="Secunde între rulări (cu --loop).")

    @inject
    def handle(self, *args, check_service: CheckService = Provide[Container.check_service], **options):
        while True:
            summary = check_service.run_due_checks()
            self.stdout.write(
                f"Verificate: {summary['checked']} · fără credite: {summary['skipped_no_credits']} "
                f"· fără abonament: {summary['skipped_no_plan']}"
            )
            if not options["loop"]:
                return
            time.sleep(options["every"])
