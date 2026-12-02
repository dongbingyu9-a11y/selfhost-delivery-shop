#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""自建交付台：下单、付款、发货、到期停用、账目自动记。
单文件，Python 3.8+ 直接跑，无第三方依赖。
"""
import json, os, secrets, sqlite3, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
DB = os.environ.get("SHOP_DB", os.path.join(HERE, "shop.db"))
TOKEN_FILE = os.path.join(HERE, "admin.token")
PORT = int(os.environ.get("SHOP_PORT", "8896"))

SKUS = {
    "monthly": {"name": "包月", "price": 39, "days": 30},
    "yearly":  {"name": "包年", "price": 299, "days": 365},
}


def admin_token():
    if not os.path.exists(TOKEN_FILE):
        with open(TOKEN_FILE, "w") as f:
            f.write(secrets.token_urlsafe(24))
        os.chmod(TOKEN_FILE, 0o600)
    return open(TOKEN_FILE).read().strip()


def db():
    c = sqlite3.connect(DB, timeout=15)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA busy_timeout=8000")
    c.executescript(
        """
    CREATE TABLE IF NOT EXISTS orders(
      id TEXT PRIMARY KEY, sku TEXT, price REAL, buyer TEXT,
      status TEXT DEFAULT 'pending', created INTEGER, delivered INTEGER, key TEXT);
    CREATE TABLE IF NOT EXISTS cards(
      key TEXT PRIMARY KEY, order_id TEXT, sku TEXT, price REAL,
      created INTEGER, expires INTEGER, status TEXT DEFAULT 'active');
    """
    )
    c.commit()
    return c


def sweep(c):
    """到期作废：每次有人访问时顺手查一次，不跑后台定时任务。"""
    t = int(time.time())
    rows = c.execute("SELECT key FROM cards WHERE status='active' AND expires<?", (t,)).fetchall()
    for r in rows:
        c.execute("UPDATE cards SET status='expired' WHERE key=?", (r["key"],))
    c.commit()
    return len(rows)


def issue(c, sku, buyer, order_id):
    spec = SKUS[sku]
    key = secrets.token_urlsafe(18)
    t = int(time.time())
    c.execute(
        "INSERT OR REPLACE INTO orders(id,sku,price,buyer,status,created,delivered,key)"
        " VALUES(?,?,?,?,?,?,?,?)",
        (order_id, sku, spec["price"], buyer or "", "delivered", t, t, key),
    )
    c.execute(
        "INSERT OR REPLACE INTO cards(key,order_id,sku,price,created,expires,status)"
        " VALUES(?,?,?,?,?,?,?)",
        (key, order_id, sku, spec["price"], t, t + spec["days"] * 86400, "active"),
    )
    c.commit()
    return {
        "ok": True,
        "order_id": order_id,
        "key": key,
        "sku": sku,
        "price": spec["price"],
        "expires_at": t + spec["days"] * 86400,
    }


class H(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        b = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(b)

    def _json(self, code, obj):
        self._send(code, json.dumps(obj, ensure_ascii=False))

    def _admin_ok(self, body=None):
        tok = self.headers.get("X-Admin-Token", "").strip()
        if tok and tok == admin_token():
            return True
        if body and body.get("secret") == admin_token():
            return True
        return False

    def do_GET(self):
        p = self.path.split("?")[0]
        c = db()
        sweep(c)
        try:
            if p in ("/", "/index.html"):
                c.close()
                with open(os.path.join(HERE, "index.html"), encoding="utf-8") as f:
                    return self._send(200, f.read(), "text/html; charset=utf-8")
            if p == "/api/skus":
                c.close()
                return self._json(200, {"ok": True, "skus": SKUS})
            if p.startswith("/order/"):
                oid = p.rsplit("/", 1)[-1]
                row = c.execute(
                    "SELECT id,sku,price,status,created,key FROM orders WHERE id=?", (oid,)
                ).fetchone()
                c.close()
                if not row:
                    return self._json(404, {"ok": False, "msg": "没有这个订单"})
                return self._json(200, {"ok": True, "order": dict(row)})
            if p == "/qr.png":
                fp = os.path.join(HERE, "qr.png")
                c.close()
                if not os.path.exists(fp):
                    return self._send(404, "no qr")
                with open(fp, "rb") as f:
                    return self._send(200, f.read(), "image/png")
            if p == "/api/ledger":
                if not self._admin_ok():
                    c.close()
                    return self._json(403, {"ok": False, "msg": "需要管理员口令"})
                total = c.execute(
                    "SELECT COUNT(*) n, COALESCE(SUM(price),0) s FROM orders WHERE status='delivered'"
                ).fetchone()
                month = c.execute(
                    "SELECT COUNT(*) n, COALESCE(SUM(price),0) s FROM orders WHERE status='delivered' AND created>=?",
                    (int(time.time()) - 30 * 86400,),
                ).fetchone()
                pend = c.execute("SELECT COUNT(*) n FROM orders WHERE status='pending'").fetchone()
                rows = c.execute(
                    "SELECT id,sku,price,buyer,status,created FROM orders ORDER BY created DESC LIMIT 100"
                ).fetchall()
                c.close()
                return self._json(200, {
                    "ok": True,
                    "total": dict(total),
                    "last30": dict(month),
                    "pending": pend["n"],
                    "orders": [dict(r) for r in rows],
                })
            c.close()
            return self._json(404, {"ok": False})
        except Exception as e:
            c.close()
            return self._json(500, {"ok": False, "msg": str(e)[:200]})

    def do_POST(self):
        p = self.path.split("?")[0]
        ln = int(self.headers.get("Content-Length", 0) or 0)
        raw = self.rfile.read(ln) if ln else b""
        try:
            body = json.loads(raw.decode("utf-8")) if raw else {}
        except Exception:
            body = {}
        c = db()
        try:
            if p == "/api/order":
                sku = body.get("sku") or "monthly"
                if sku not in SKUS:
                    c.close()
                    return self._json(400, {"ok": False, "msg": "没有这个商品"})
                oid = body.get("order_id") or ("O" + secrets.token_hex(6))
                t = int(time.time())
                c.execute(
                    "INSERT OR REPLACE INTO orders(id,sku,price,buyer,status,created,delivered,key)"
                    " VALUES(?,?,?,?,?,?,?,?)",
                    (oid, sku, SKUS[sku]["price"], body.get("buyer") or "", "pending", t, 0, ""),
                )
                c.commit()
                c.close()
                return self._json(200, {
                    "ok": True, "order_id": oid, "sku": sku,
                    "price": SKUS[sku]["price"], "pay": "/qr.png",
                })
            if p in ("/api/confirm", "/api/pay/notify"):
                if not self._admin_ok(body):
                    c.close()
                    return self._json(403, {"ok": False, "msg": "口令不对"})
                sku = body.get("sku") or "monthly"
                if sku not in SKUS:
                    c.close()
                    return self._json(400, {"ok": False, "msg": "没有这个商品"})
                oid = body.get("order_id") or ("O" + secrets.token_hex(6))
                amt = body.get("amount")
                if amt is not None and abs(float(amt) - SKUS[sku]["price"]) > 0.01:
                    c.close()
                    return self._json(400, {"ok": False, "msg": "金额对不上，不发货"})
                r = issue(c, sku, body.get("buyer"), oid)
                c.close()
                return self._json(200, r)
            c.close()
            return self._json(404, {"ok": False})
        except Exception as e:
            c.close()
            return self._json(500, {"ok": False, "msg": str(e)[:200]})

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    admin_token()
    print("交付台启动: http://127.0.0.1:%d/" % PORT)
    print("管理员口令文件: %s" % TOKEN_FILE)
    ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
