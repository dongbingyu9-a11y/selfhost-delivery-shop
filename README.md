# 自建交付台

给做数字商品的人用的一套最小交付系统：买家扫码付款，订单自动成立，你确认收款后卡密自动发给他，到期自动作废，账目自动记。

不依赖任何第三方发卡平台，不抽成，不看脸色，自己的服务器自己管。

在线演示：https://peilin.online/delivery/

## 它能干什么

- 商品价格和有效期写在代码里（`SKUS`），改价改时长只动这一处
- 下单即建单，订单号给买家，买家凭订单号随时查发货状态和卡密
- 收款码放 `qr.png`，买家付完钱你在管理页点一下“确认收款”，卡密当场生成
- 卡密带有效期，到期自动作废（有人访问时顺手查一次，不跑后台定时任务）
- 账本自动记：总笔数、总金额、近 30 天、待确认订单

## 跑起来

```bash
python3 shop.py
```

浏览器打开 `http://127.0.0.1:8896/`。

第一次启动会在同目录生成 `admin.token`，那串就是管理员口令，自己存好。

## 放到公网

前面挂 Nginx 反代，配好 HTTPS：

```nginx
location / {
    proxy_pass http://127.0.0.1:8896;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
}
```

服务只绑 127.0.0.1，只有 Nginx 能访问到它。

## 收款怎么对

两种模式，选一种。

**手动确认**（刚起步够用）

买家扫 `qr.png` 付款，你到管理页点“确认收款”，系统发卡。买家刷新查单页就拿到卡密。

**自动回调**（量上来了再上）

用你的支付平台回调地址指向 `/api/confirm`，带上 `secret`（就是 admin.token）、`order_id`、`sku`、`amount`：

```bash
curl -X POST http://127.0.0.1:8896/api/confirm \
  -H 'Content-Type: application/json' \
  -d '{"secret":"你的口令","order_id":"O1a2b3c4d5e","sku":"monthly","amount":39}'
```

金额对不上直接拒发，不会白送卡。

## 目录里有什么

- `shop.py` — 服务本体，单文件，无第三方依赖
- `index.html` — 买 / 查单 / 管理三合一页面
- `manual.md` — 给买家看的使用说明
- `qr.png` — 你的收款码，自己放进来，默认没有

## 几个要注意的地方

- `admin.token` 和 `shop.db` 不要提交进 Git，已经写进 `.gitignore`
- `admin.token` 是唯一的管理口令，泄露等于别人能给自己发卡
- 卡密在订单和账本里是明文存的，量大了建议改成哈希比对

## 适合谁

做网盘资源、教程、模板、插件这类数字商品的个体和小团队。

不适合需要支付平台商户资质、要做多用户分账的场景——那用正经的发卡系统更快。

## 不想自己折腾服务器？

说一声，我给你装好：源码和配置全归你，改一次不另收费。

发需求到 peilinhire2933717071@euploading.com，或者打开 https://peilin.online/delivery/ 留一条，我当天回方案和报价。
