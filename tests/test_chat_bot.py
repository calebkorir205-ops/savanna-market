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

    def test_iphones_with_missing_assets_are_not_listed(self):
        with store.app.test_client() as client:
            response = client.get("/")

        page = response.get_data(as_text=True)
        response.close()
        self.assertNotIn('id:"iphone-16"', page)

    def test_available_iphone_assets_are_served(self):
        for filename in ("i 13.webp", "i 15.webp", "1 17.webp", "i 18.webp"):
            with store.app.test_client() as client:
                response = client.get("/images/iphones/" + filename)

            self.assertEqual(response.status_code, 200)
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

    def test_cabinet_catalog_is_listed_and_images_are_served(self):
        with store.app.test_client() as client:
            page_response = client.get("/")

        page = page_response.get_data(as_text=True)
        page_response.close()
        for cabinet_id, price in (
            ("cabinet-tall-dark", 520),
            ("cabinet-light-display", 680),
            ("cabinet-mahogany", 790),
            ("cabinet-dark-side", 450),
            ("cabinet-sage-kitchen", 980),
            ("cabinet-modern-white", 760),
            ("cabinet-walnut-kitchen", 620),
            ("cabinet-burgundy-kitchen", 890),
        ):
            self.assertIn(f'id:"{cabinet_id}"', page)
            self.assertIn(f'price:{price}', page)

        for filename in ("cabinet1.webp", "cabinet2.webp", "cabinet3.webp", "cabinet4.webp",
                         "cabinet5.jfif", "cabinet6.jfif", "cabinet7.jfif", "cabinet8.jfif"):
            with store.app.test_client() as client:
                image_response = client.get(f"/images/cabinets/{filename}")
            self.assertEqual(image_response.status_code, 200)
            image_response.close()

    def test_microwave_catalog_is_listed_and_images_are_served(self):
        filenames = (
            "Oraimo Infigrill Inverter 23L.webp",
            "MIka Microwave Oven 20L.webp",
            "LG MS2042DB Microwave Oven.webp",
            "hisense microwave.webp",
            "20L Manual Microwave.webp",
            "Ramtons 25L Microwave.webp",
            "Ramtons 20l RM.webp",
            "oraimo microwave.webp",
            "oraimo infiwave Nova 3-in-1 microwave.webp",
            "samsung solo microwave.webp",
            "Samsung MS23K3515AS Solo Microwave Oven.webp",
            "VON VAMS-20DGM Microwave Oven.webp",
        )
        with store.app.test_client() as client:
            page_response = client.get("/")
            for filename in filenames:
                image_response = client.get("/images/microwave/" + filename)
                self.assertEqual(image_response.status_code, 200)
                image_response.close()

        page = page_response.get_data(as_text=True)
        page_response.close()
        for listing_id in (
            "microwave-oraimo-infigrill", "microwave-mika-20l", "microwave-lg-ms2042db",
            "microwave-hisense", "microwave-20l-manual", "microwave-ramtons-25l",
            "microwave-ramtons-20l", "microwave-oraimo", "microwave-oraimo-nova",
            "microwave-samsung-solo", "microwave-samsung-ms23k3515as", "microwave-von-vams20dgm",
        ):
            self.assertIn(f'id:"{listing_id}"', page)

    def test_washing_machine_catalog_is_listed_and_images_are_served(self):
        filenames = (
            "TCL 10kg Wi-Fi Washer Dryer Inverter.webp",
            "Synix 10kg Twin tub Top load washing machine.webp",
            "samsung 8kg front load washing machine.webp",
            "Midea 10kg Semi-Automatic Twin Tub Washing machine.webp",
            "LG 15-8kg wash + dry.webp",
            "LG 12KG F4V9BWP2EE AI.webp",
            "LG 12-8kg Ai DD dry washer.webp",
            "hisense front load washing machine.webp",
            "Globalstar washing machine strong Laundry Appliance.webp",
            "Globalstar -8kg Front loader wash and spin washing machine.webp",
        )
        with store.app.test_client() as client:
            page_response = client.get("/")
            for filename in filenames:
                image_response = client.get("/images/washing machine/" + filename)
                self.assertEqual(image_response.status_code, 200)
                image_response.close()

        page = page_response.get_data(as_text=True)
        page_response.close()
        for listing_id in (
            "washer-tcl-10kg", "washer-synix-10kg-twin", "washer-samsung-8kg",
            "washer-midea-10kg-twin", "washer-lg-15-8kg", "washer-lg-12kg-ai",
            "washer-lg-12-8kg-ai-dd", "washer-hisense-front", "washer-globalstar-heavy",
            "washer-globalstar-8kg",
        ):
            self.assertIn(f'id:"{listing_id}"', page)

    def test_blender_catalog_is_listed_and_images_are_served(self):
        filenames = (
            "Nunix 500w 2-in-1 Blender.webp",
            "Vitron 1.5L Blender 350w.webp",
            "Eurochef 2-in-1 blender and grinder.webp",
            "Oraimo smartBlender 1.5l.webp",
            "Ailyons 2-in-1 Blender & Grinder.webp",
        )
        with store.app.test_client() as client:
            page_response = client.get("/")
            for filename in filenames:
                image_response = client.get("/images/blender/" + filename)
                self.assertEqual(image_response.status_code, 200)
                image_response.close()

        page = page_response.get_data(as_text=True)
        page_response.close()
        for listing_id in (
            "blender-nunix-500w", "blender-vitron-350w", "blender-eurochef",
            "blender-oraimo-smart", "blender-ailyons",
        ):
            self.assertIn(f'id:"{listing_id}"', page)

    def test_folder_phone_catalog_is_listed_and_images_are_served(self):
        filenames = (
            "google pixel 10 pro.webp",
            "google pixel 7.webp",
            "google pixel 9 pro xl.webp",
            "googlle pixel 11 pro.webp",
            "samsung galaxy z fold 5.webp",
            "samsung galaxy z fold 7 ultra.webp",
            "samsung galaxy z fold 8 ultra.webp",
            "samsung galaxy z trifold.webp",
        )
        with store.app.test_client() as client:
            page_response = client.get("/")
            for filename in filenames:
                image_response = client.get("/images/phones/" + filename)
                self.assertEqual(image_response.status_code, 200)
                image_response.close()

        page = page_response.get_data(as_text=True)
        page_response.close()
        for listing_id in (
            "phone-pixel-10-pro", "phone-pixel-7", "phone-pixel-9-pro-xl",
            "phone-pixel-11-pro", "phone-galaxy-z-fold5", "phone-galaxy-z-fold7-ultra",
            "phone-galaxy-z-fold8-ultra", "phone-galaxy-z-trifold",
        ):
            self.assertIn(f'id:"{listing_id}"', page)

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
