"""Logic for the audit log. The back office reads the log; it never changes it."""


class AuditService:
    def __init__(self, repository):
        self.repository = repository

    def entry_list(self, action=None, search=None):
        return self.repository.get_entries(action or None, (search or "").strip() or None)

    def action_list(self):
        return list(self.repository.get_actions())
