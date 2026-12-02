# 自己写了个发卡交付台：一个 Python 文件，一条 Docker 命令

想卖自己整理的数字商品（网盘资料、模板、教程），试了一圈现成的发卡平台，烦在三处：一是抽成，二是平台跑路你人财两空，三是提现慢到要等。干脆自己写一个。

写完发现一共三百多行，一个 `shop.py`，加一个 `Dockerfile`。现在开源出来了：https://github.com/dongbingyu9-a11y/selfhost-delivery-shop

先说清楚它不是什么，省得你装完发现不是想要的东西。

## 边界

它只服务一个人：自己有一堆数字商品要卖、量不大、但希望自动化发货和到期停用的人。

它不做多用户分账，不做多币种，不做营销页，不做你懒得写的那套运营后台。TLS 交给 Nginx，数据库就是本机一个 sqlite 文件。你要的是淘宝级商城，这东西不合适；你要的是"扫码付钱自动给我一个卡密"，它刚好。

## 数据只有两张表

一张 orders，记订单；一张 cards，记卡密和有效期。就这些。

```sql
CREATE TABLE IF NOT EXISTS orders(
  id TEXT PRIMARY KEY, sku TEXT, price REAL, buyer TEXT,
  status TEXT DEFAULT 'pending', created INTEGER, delivered INTEGER, key TEXT);

CREATE TABLE IF NOT EXISTS cards(
  key TEXT PRIMARY KEY, order_id TEXT, sku TEXT, price REAL,
  created INTEGER, expires INTEGER, status TEXT DEFAULT 'active');
```

用 sqlite 是因为它跟着服务一起走，备份就是拷一个文件。要是量大到 sqlite 撑不住，那说明你该上正经系统了。

商品价格和有效期写在代码里一处：

```python
SKUS = {
    "monthly": {"name": "包月", "price": 39, "days": 30},
    "yearly":  {"name": "包年", "price": 299, "days": 365},
}
```

改价改时长只动这一行。

## 付款到发货

两种模式。

刚起步用手动就够：买家扫你的收款码付款，你打开管理页点一下"确认收款"，卡密当场生成，买家刷新订单页拿走。

量上来了接自动回调：把支付平台的回调地址指向 `/api/confirm`，带上 `secret`、`order_id`、`sku`、`amount`。这里有个地方我比较在意——**金额必须校验，对不上直接拒发，不发卡**。

```python
amt = body.get("amount")
if amt is not None and abs(float(amt) - SKUS[sku]["price"]) > 0.01:
    return self._json(400, {"ok": False, "msg": "金额对不上，不发货"})
```

不校验金额的回调接口，等于把发卡权限公开了。多写三行的事。

`secret` 就是首次启动时随机生成写进 `admin.token` 的那串。这个文件别提交进仓库，`.gitignore` 里已经带了。

## 到期作废，不跑定时任务

卡密带有效期，到期要停用。我一开始想写个 cron 每分钟查一次，后来觉得没必要——**每次有人访问时顺手查一次过期就够了**。

```python
def sweep(c):
    """到期作废：每次有人访问时顺手查一次，不跑后台定时任务。"""
    t = int(time.time())
    rows = c.execute("SELECT key FROM cards WHERE status='active' AND expires<?", (t,)).fetchall()
    for r in rows:
        c.execute("UPDATE cards SET status='expired' WHERE key=?", (r["key"],))
    c.commit()
    return len(rows)
```

一天卖不了几单的时候，少一个 cron 就少一个会挂的东西。

## 几个我自己踩过的点

卡密用 `secrets.token_urlsafe(18)` 生成，别用 uuid，也别用递增数字——能被猜到的东西不算卡密。

管理员口令首次启动生成后 `chmod 600`，然后加到 `.gitignore` 里。

卡密目前是明文存在 orders 和 cards 两张表里的。量小无所谓，量大以后应该改成哈希比对。这是现在这个版本的已知短板，不是遗漏。

服务只绑 `127.0.0.1`，前面挂 Nginx 反代，别直接对外开一个明文 HTTP 的下单接口。

## 跑起来

有 Docker：

```bash
sh install.sh
```

没有的话 `python3 shop.py` 也行，Python 3.8 以上，不需要装任何第三方包。

起来之后把收款码图片命名成 `qr.png` 放在同目录，管理页上就会出现它。首次启动会生成 `admin.token`，那串是你的管理员口令。

## 账本

管理页里能看到：总笔数、总金额、近 30 天、还有几单等着确认。订单表本身也能直接用 sqlite 查。

```bash
sqlite3 shop.db "select id,sku,price,status,created from orders order by created desc limit 20;"
```

## 要人帮你装

不想自己折腾 Nginx 和 HTTPS 的话，可以找我代装到你自己的机器上，源码和配置归你。发需求到 peilinhire2933717071@euploading.com，或者看 https://peilin.online/delivery/ 那个页面。

代码全在仓库里，先读一遍再用。
