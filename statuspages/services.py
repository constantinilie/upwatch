"""Business logic for status pages. Data access goes through the injected StatusPageRepository."""
from django.core.exceptions import ValidationError


class StatusPageService:
    def __init__(self, repository):
        self.repository = repository

    def status_page_list(self):
        return self.repository.get_all()

    def status_page_get(self, pk):
        return self.repository.get_by_id(pk)

    def status_page_set_public(self, status_page, is_public):
        """Publishes / unpublishes a status page (e.g. taking down a page with problematic content)."""
        if status_page.is_public == is_public:
            state = "publică" if is_public else "retrasă"
            raise ValidationError(f"Pagina „{status_page.title}” este deja {state}.")
        return self.repository.update(status_page, is_public=is_public)

    def status_page_delete(self, status_page):
        """Hard delete. Safe because no history (incidents, checks, invoices) depends on a status page;
        only the page-monitor links disappear, the monitors themselves stay.
        A public page must be withdrawn first, so visitors don't hit a 404 by surprise."""
        if status_page.is_public:
            raise ValidationError(f"Pagina „{status_page.title}” este publică. Retrage-o înainte de a o șterge.")
        self.repository.delete(status_page)
