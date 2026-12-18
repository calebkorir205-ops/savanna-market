import os
import unittest
from unittest.mock import patch

import app as store


class ChatBotTests(unittest.TestCase):
    def test_owner_chat_endpoints_are_removed(self):
        routes = {rule.rule for rule in store.app.url_map.iter_rules()}
        self.assertNotIn("/admin", routes)
        self.assertNotIn("/api/chat/send", routes)
        self.assertNotIn("/api/chat/<cid>", routes)
        self.assertNotIn("/api/admin/chats", routes)
        self.assertNotIn("/api/admin/reply", routes)

    def test_storefront_uses_local_assistant_and_whatsapp_placeholder(self):
        with store.app.test_client() as client:
            response = client.get("/")

        self.assertEqual(response.status_code, 200)
        page = response.get_data(as_text=True)
        response.close()
        self.assertIn("Savanna Market assistant", page)
        self.assertIn('const WHATSAPP_LINK="https://wa.me/message/E2RAI5KCI4GCP1"', page)
        self.assertIn("const answer=message=>", page)
        self.assertNotIn("cdn.socket.io", page)
        self.assertNotIn("/api/chat/send", page)

    def test_favicon_assets_are_served(self):
        with store.app.test_client() as client:
            response = client.get("/images/favicon_io%20(1)/favicon-32x32.png")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.mimetype, "image/png")
        response.close()

    def test_bedroom_set_image_is_served(self):
        with store.app.test_client() as client:
            response = client.get("/images/Bedroom%20Furniture%20set.jpg")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.mimetype, "image/jpeg")
        response.close()

    def test_bedroom_set_price_is_listed(self):
        with store.app.test_client() as client:
            response = client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertIn('name:"Bedroom furniture set"', response.get_data(as_text=True))
        self.assertIn("price:899", response.get_data(as_text=True))
        response.close()

    def test_dining_prices_are_listed(self):
        with store.app.test_client() as client:
            response = client.get("/")

        page = response.get_data(as_text=True)
        response.close()
        for listing in (
            'id:"dining-table-light",category:"furniture",name:"Light-Wood Dining Table & Chairs",room:"Dining",price:250',
            'id:"dining-chairs-neutral",category:"furniture",name:"Contemporary Upholstered Dining Chairs",room:"Dining",price:450',
            'id:"dining-set-classic",category:"furniture",name:"Classic Dark Dining Set",room:"Dining",price:420',
            'id:"dining-chairs-wood",category:"furniture",name:"Wood-Tone Dining Chairs",room:"Dining",price:350',
        ):
            self.assertIn(listing, page)

    def test_catalog_items_are_excluded_from_sofa_checkout(self):
        with store.app.test_client() as client:
            response = client.get("/")

        page = response.get_data(as_text=True)
        response.close()
        self.assertIn("Catalog products are not included in the current sofa checkout.", page)
        self.assertIn("if(catalogCart.length)return", page)

    def test_checkout_is_disabled_until_payment_and_database_are_configured(self):
        with patch.dict(os.environ, {"PAYMENTS_ENABLED": "1"}, clear=True):
            with store.app.test_client() as client:
                config = client.get("/api/config")
                checkout = client.post("/api/checkout", json={})

        self.assertFalse(config.get_json()["payments_enabled"])
        self.assertEqual(checkout.status_code, 503)
        self.assertEqual(checkout.get_json()["error"], "Online checkout is not enabled yet.")

    def test_checkout_config_enables_only_when_required_variables_are_present(self):
        settings = {
            "PAYMENTS_ENABLED": "1",
            "PAYSTACK_SECRET_KEY": "test-key",
            "DB_HOST": "db.example",
            "DB_USER": "shop",
            "DB_PASS": "secret",
            "DB_NAME": "shop",
            "PUBLIC_URL": "https://shop.example",
        }
        with patch.dict(os.environ, settings, clear=True):
            with store.app.test_client() as client:
                response = client.get("/api/config")

        self.assertTrue(response.get_json()["payments_enabled"])


if __name__ == "__main__":
    unittest.main()
