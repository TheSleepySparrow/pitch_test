from unittest.mock import patch

from django.test import Client, TestCase

from .models import Link


class ShortenerTests(TestCase):
    def setUp(self):
        self.client = Client(enforce_csrf_checks=True)
        self.assertContains(self.client.get("/"), "Получить")
        self.headers = {"X-CSRFToken": self.client.cookies["csrftoken"].value}

    def create(self, data):
        return self.client.post(
            "/api/links/", data, content_type="application/json", headers=self.headers
        )

    def test_same_url_creates_independent_links_and_counts_redirects(self):
        url = "https://example.com/path?q=1"
        first = self.create({"url": f" {url} ", "description": "Пример"})
        second = self.create({"url": url})
        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 201)
        self.assertNotEqual(first.json()["id"], second.json()["id"])
        self.assertRegex(first.json()["code"], r"^[A-Za-z0-9]{8}$")
        path = first.json()["short_path"]
        self.assertEqual(len(path), 10)
        self.assertEqual(first.json()["short_url"], f"http://testserver{path}")
        for _ in range(2):
            response = self.client.get(path)
            self.assertRedirects(response, url, fetch_redirect_response=False)
            self.assertEqual(response["Cache-Control"], "no-store")
        self.assertEqual(self.client.head(path).status_code, 405)
        self.assertEqual(Link.objects.get(pk=first.json()["id"]).visits, 2)
        self.assertEqual(Link.objects.get(pk=second.json()["id"]).visits, 0)

    def test_invalid_input_and_missing_csrf_do_not_create_links(self):
        for value in ("example.com", "ftp://example.com", "https://", "http://example.com:99999", 42, " "):
            with self.subTest(value=value):
                response = self.create({"url": value})
                self.assertEqual(response.status_code, 400)
                self.assertIn("url", response.json()["errors"])
        self.assertEqual(self.create("{").status_code, 400)
        self.assertEqual(self.create({"url": "https://example.com", "description": "a" * 256}).status_code, 400)
        self.assertEqual(self.client.post("/api/links/", {}, content_type="application/json").status_code, 403)
        self.assertFalse(Link.objects.exists())

    def test_collision_retries_and_does_not_overwrite_deleted_link(self):
        existing = Link.objects.create(url="https://example.com/old", code="AbCd1234", is_deleted=True)
        with patch("links.models.generate_code", side_effect=[existing.code, "NewC1234"]):
            link = Link.objects.create(url="https://example.com/new")
        self.assertEqual(link.code, "NewC1234")
        existing.refresh_from_db()
        self.assertEqual(existing.url, "https://example.com/old")
        link.description = "Updated"
        link.save()
        self.assertEqual(link.code, "NewC1234")

    def test_short_and_legacy_urls_share_one_time_counter(self):
        link = Link.objects.create(url="https://example.com/", is_one_time=True)
        self.assertEqual(self.client.head(f"/{link.code}/").status_code, 405)
        self.assertEqual(self.client.get(f"/{link.code}/").status_code, 302)
        self.assertEqual(self.client.get(f"/{link.pk}/").status_code, 404)
        self.assertEqual(self.client.get(f"/{link.code}/").status_code, 404)
        link.refresh_from_db()
        self.assertEqual(link.visits, 1)

    def test_soft_delete_preserves_counter_and_disables_redirect(self):
        client = Client(enforce_csrf_checks=True)
        link = Link.objects.create(url="https://example.com/", visits=3)
        delete_path = f"/links/{link.pk}/delete/"
        client.get("/links/")
        self.assertEqual(client.get(delete_path).status_code, 405)
        self.assertEqual(client.post(delete_path).status_code, 403)
        link.refresh_from_db()
        self.assertFalse(link.is_deleted)

        response = client.post(delete_path, headers={
            "X-CSRFToken": client.cookies["csrftoken"].value,
        })
        self.assertRedirects(response, "/links/")
        self.assertContains(client.get("/links/"), "Ссылок пока нет.")
        self.assertContains(client.get("/links/", {"q": str(link.pk)}), "ничего не найдено")
        self.assertEqual(client.get(f"/{link.code}/").status_code, 404)
        link.refresh_from_db()
        self.assertTrue(link.is_deleted)
        self.assertEqual(link.visits, 3)

    def test_html_form_without_javascript(self):
        client = Client(enforce_csrf_checks=True)
        client.get("/")
        token = {"csrfmiddlewaretoken": client.cookies["csrftoken"].value}
        self.assertEqual(client.post("/", {"url": "https://example.com/"}).status_code, 403)
        invalid = client.post("/", {**token, "url": "example.com", "description": "Сохранить", "one_time": "on"})
        self.assertContains(invalid, "http:// или https://", status_code=400)
        self.assertContains(invalid, 'value="Сохранить"', status_code=400)
        self.assertFalse(Link.objects.exists())
        response = client.post("/", {**token, "url": "http://example.com/", "one_time": "on"})
        link = Link.objects.get()
        self.assertRedirects(response, f"/links/?q={link.code}")
        self.assertTrue(link.is_one_time)
