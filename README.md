# Savanna Market (USD): Flask storefront with optional Paystack checkout

Flask serves the store (`static/index.html`) and payment API from one address. All existing prices and charges are in US dollars.

## Run it locally
1. Create and activate a virtual environment, then install dependencies:
   - PowerShell: `python -m venv .venv`, `.\.venv\Scripts\Activate.ps1`
   - macOS/Linux: `python -m venv .venv`, `source .venv/bin/activate`
   - All platforms: `pip install -r requirements.txt`
2. In MySQL: `CREATE DATABASE sofa;` and create a user with access. The `orders` table is created on first start.
3. Copy `.env.example` to `.env` (`Copy-Item .env.example .env` in PowerShell; `cp .env.example .env` on macOS/Linux) and fill it in.
4. Paystack: configure an account that supports your business and USD payments, then copy your **test secret key** from Settings > API Keys & Webhooks into `.env`.
5. Start a tunnel: `ngrok http 5000` and put the https URL in `PUBLIC_URL`.
6. In Paystack Settings > API Keys & Webhooks, set the **Webhook URL** to `PUBLIC_URL/api/paystack/webhook`.
7. Run `python app.py` and open the ngrok URL. Pay with one of Paystack's test cards (listed in their docs).

## Going live
Complete Paystack's business verification, switch `PAYSTACK_SECRET_KEY` to the live key, update the webhook URL, and run behind HTTPS. For production, run the Flask app with Gunicorn behind nginx, for example `gunicorn -b 127.0.0.1:5000 app:app`. Test with the cheapest order first.

## Deploy on Railway
1. Create a Railway project from the public `nauttygamer-design/savanna-market` GitHub repository. The `Procfile` starts the Flask app with Gunicorn.
2. Add the MySQL connection variables (`DB_HOST`, `DB_USER`, `DB_PASS`, `DB_NAME`) in Railway's service variables. Keep credentials out of GitHub.
3. Leave `PAYMENTS_ENABLED=0` while launching the catalog. Browsing works without Paystack; checkout remains disabled.
4. When ready to accept orders, add `PAYSTACK_SECRET_KEY` and `PUBLIC_URL` as Railway variables, then set `PAYMENTS_ENABLED=1`. Checkout stays disabled until all required values are present.

## How it works
- The browser sends only product ids, material, quantity and delivery zone. The server works out the price from its own table, so totals cannot be tampered with.
- `/api/checkout` saves the order as Pending and asks Paystack for a hosted checkout page, then the browser is redirected there.
- After payment the customer returns to the store. The server confirms the payment with Paystack (and also accepts Paystack's signed webhook), then marks the order Paid.

Keep prices in `app.py` (`PRODUCTS`, `MATS`, `ZONES`) in sync with `static/index.html`.

## Store assistant and WhatsApp
- "Chat with us" uses a local keyword-based assistant for product, price, delivery, warranty, material and checkout questions. Messages stay in the customer's browser and are not sent to the store or a third-party service.
- The WhatsApp button is configured to open the store's WhatsApp contact link.
- The former owner chat, operator inbox and chat API have been removed.
