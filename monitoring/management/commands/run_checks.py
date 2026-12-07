"""python manage.py run_checks          # one run over the due monitors
python manage.py run_checks --loop   # keeps running, one run every --every seconds (Ctrl+C to stop)
"""
import logging
import time

from dependency_injector.wiring import Provide, inject
from django.core.management.base import BaseCommand

from config.container import Container
from monitoring.services import CheckService

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = "Verifică monitoarele scadente și consumă credite pentru fiecare verificare."

    def add_arguments(self, parser):
        parser.add_argument("--loop", action="store_true", help="Rulează continuu.")
        parser.add_argument("--every", type=int, default=30, help="Secunde între rulări (cu --loop).")

    @inject
    def handle(self, *args, check_service: CheckService = Provide[Container.check_service], **options):
        while True:
            try:
                summary = check_service.run_due_checks()
            except Exception:
                # A failed run means no monitor is being checked: the one thing UpWatch must not stop doing.
                logger.critical("Check run failed, monitors are not being checked", exc_info=True)
                if not options["loop"]:
                    raise
                time.sleep(options["every"])
                continue
            self.stdout.write(
                f"Verificate: {summary['checked']} · fără credite: {summary['skipped_no_credits']} "
                f"· fără abonament: {summary['skipped_no_plan']}"
            )
            if not options["loop"]:
                return
            time.sleep(options["every"])
