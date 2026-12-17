# 部门：采集箱部

## 职责
管理公共采集箱商品：查询、新增、编辑、删除；认领到平台采集箱。

## 引擎
全程 **API**（妙手完整开放了采集箱 CRUD）。

## API 调用
公共采集箱：`miaoshou-erp-common-collectbox-manage/scripts/collectbox_crud.py`
```bash
cd "%USERPROFILE%/.workbuddy/skills/miaoshou-erp-common-collectbox-manage"
python scripts/collectbox_crud.py doctor              # 自检
python scripts/collectbox_crud.py doctor --check-api  # 连接口自检
python scripts/collectbox_crud.py list --status noClaimed --page 1 --size 20
python scripts/collectbox_crud.py detail --id <id>
# 写操作（需确认）：add / edit / delete
```
认领：`miaoshou-erp-product-claim/scripts/claim_to_platform.py`
```bash
python scripts/claim_to_platform.py platforms                          # 支持的平台
python scripts/claim_to_platform.py detail --detail-id <id>
python scripts/claim_to_platform.py claim --detail-ids <id> --platform tiktok
```
支持平台：tiktok / tiktokGlobal / shopee / shopeeGlobal / ozon / pddkj / pddkjChoice / mercadolibre。

## 卡点
认领、删除是写操作——执行前复述计划等确认。

## 部门状态
- ✅ 全部可用（实测 list / doctor / platforms 正常）
- 当前数据：公共采集箱 0 商品（需先采集）
