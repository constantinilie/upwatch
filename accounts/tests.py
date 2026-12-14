"""Public endpoints: login is rate limited and the database test page is staff only."""
from django.test import TestCase, override_settings

LOCMEM_CACHE = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}


@override_settings(CACHES=LOCMEM_CACHE)
class PublicEndpointTests(TestCase):
    def test_login_is_throttled_per_ip(self):
        statuses = [
            self.client.post("/api/v1/auth/token/", {"email": "x@upwatch.test", "password": "wrong"}).status_code
            for _ in range(11)
        ]
        self.assertNotIn(429, statuses[:10])
        self.assertEqual(statuses[10], 429)

    def test_test_db_page_needs_staff(self):
        response = self.client.get("/test-db/")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/admin/login/", response["Location"])
