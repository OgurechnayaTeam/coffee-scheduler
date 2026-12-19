from django.test import SimpleTestCase


class HomepageTests(SimpleTestCase):
    def test_homepage_redirects_to_swagger(self):
        self.assertRedirects(self.client.get("/"), "/api/docs/")
