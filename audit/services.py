"""Logic for the audit log. The back office reads the log; it never changes it."""
from . import repository


def entry_list(action=None, search=None):
    return repository.get_entries(action or None, (search or "").strip() or None)


def action_list():
    return list(repository.get_actions())
