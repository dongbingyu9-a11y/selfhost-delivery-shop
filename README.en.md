# Self-hosted delivery shop

A minimal delivery system for selling digital goods. Buyer scans your QR code and pays, you confirm the payment, the system issues the card key automatically, the key expires on its own, and every order is written to a ledger.

No third-party card-selling platform, no commission, no waiting on anyone's approval. Your own server, your own rules.

## What it does

- Products are defined in one place (`SKUS` in `shop.py`): price and how many days the key stays valid
- A checkout creates the order and returns an order ID. The buyer can look up their key any time with that ID
- Put your payment QR code in `qr.png`. After the buyer pays, press "confirm payment" in the admin page and the key is generated on the spot
- Keys carry an expiry date and are revoked automatically when they run out (checked whenever somebody visits, no background cron needed)
- The ledger keeps total orders, total money, last 30 days, and orders still waiting for confirmation

## Run it

With Docker:

```bash
sh install.sh
```

Without Docker:

```bash
python3 shop.py
```

Either way it listens on `127.0.0.1:8896`. The first start writes an `admin.token` file — that string is your admin password, keep it to yourself.

Drop your payment QR code in as `qr.png` next to the script.

## Put it behind a reverse proxy

```nginx
location / {
    proxy_pass http://127.0.0.1:8896;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
}
```

Bind it to `127.0.0.1` so only your proxy can reach it, and serve it over HTTPS.

## Accepting payment

Two ways.

**Manual** (enough to start)

The buyer pays against your QR code, you press "confirm payment" in the admin page, and the key appears. The buyer refreshes their order page and takes the key.

**Automatic** (once you have volume)

Point your payment provider's callback at `/api/confirm` and send `secret` (your `admin.token`), `order_id`, `sku` and `amount`:

```bash
curl -X POST http://127.0.0.1:8896/api/confirm \
  -H 'Content-Type: application/json' \
  -d '{"secret":"YOUR_TOKEN","order_id":"O1a2b3c4d5e","sku":"monthly","amount":39}'
```

If the amount does not match, the order is refused and no key is issued.

## Files

- `shop.py` — the whole service, one file, no third-party packages
- `index.html` — buy / check order / admin, in one page
- `manual.md` — notes for your buyers
- `qr.png` — your payment QR code, you add this yourself
- `Dockerfile`, `install.sh` — one-command setup

## Worth knowing

- Do not commit `admin.token` or `shop.db` to Git, they are already in `.gitignore`
- `admin.token` is the only admin credential. If it leaks, someone can issue keys to themselves
- Keys are stored in plain text in the orders and the ledger. Once you have real volume, switch to hashed comparison

## Who it is for

People selling digital goods: shared-drive resources, tutorials, templates, plugins. One person or a small team.

It is not built for platforms that require a licensed payment provider, or for multi-user revenue splits. For those, use a real card-selling system.

## Prefer someone to set it up for you

Say so and I will deploy it on your own machine. The source and the config are yours to keep.

Contact: peilinhire2933717071@euploading.com
Details: https://peilin.online/delivery/
