"""The check loop: one run over the due monitors every `every` seconds.

Used by `manage.py run_checks --loop` and by `manage.py runserver`, which starts it in a background
thread (settings.RUN_CHECKS_WITH_SERVER), so the checks run as soon as the app is started.
"""
import logging
import sys
import threading
import time

from django.db import close_old_connections

logger = logging.getLogger(__name__)


def run_check_loop(check_service, every, on_summary=None):
    """Runs forever. A failed run is logged as CRITICAL (Slack) and the loop goes on with the next one."""
    while True:
        try:
            summary = check_service.run_due_checks()
            if on_summary:
                on_summary(summary)
        except Exception:
            # A failed run means no monitor is being checked: the one thing UpWatch must not stop doing.
            logger.critical("Check run failed, monitors are not being checked", exc_info=True)
        finally:
            close_old_connections()  # a long-lived thread must not keep a dead database connection
        time.sleep(every)


def is_serving_process(argv, environ):
    """True only in the process that serves requests under `runserver`: with the autoreloader the
    parent process just watches files and the child (RUN_MAIN=true) serves, so the loop must not start twice.
    Other commands (migrate, shell, seed, run_checks) never start it."""
    if argv[1:2] != ["runserver"]:
        return False
    return "--noreload" in argv or environ.get("RUN_MAIN") == "true"


def start_in_background(check_service, every):
    thread = threading.Thread(
        target=run_check_loop, args=(check_service, every), name="upwatch-checks", daemon=True
    )
    thread.start()
    logger.info("Check loop started with the server (every %ss)", every)
    return thread


if __name__ == "__main__":  # self-check for is_serving_process
    assert is_serving_process(["manage.py", "runserver", "--noreload"], {})
    assert is_serving_process(["manage.py", "runserver"], {"RUN_MAIN": "true"})
    assert not is_serving_process(["manage.py", "runserver"], {})  # the reloader's watcher process
    assert not is_serving_process(["manage.py", "migrate"], {"RUN_MAIN": "true"})
    assert not is_serving_process(["manage.py"], {})
    print("ok", sys.version_info[:2])
