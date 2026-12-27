# 自动更新基础设施

GitHub Actions 每 30 分钟运行 `scripts/sync.py`，采集三款游戏的中国大陆服限时活动公告并写入 Supabase 的 `events` 表。

## 当前采集范围
- 原神：公告列表中标记为“活动”的条目。
- 崩坏：星穹铁道：图文公告列表，按标题规则筛选限时活动。
- 绝区零：活动公告及符合规则的活动说明。

接口地址和参数参考社区维护的公告接口实现，并非米哈游承诺稳定的公开 API。接口字段或访问策略变化时，采集任务可能失败；请检查 GitHub Actions 日志。来源参考：https://github.com/Dave-12138/hoyo-event-mcp 。

## 尚未接入
- 角色/武器/光锥/音擎卡池。
- 版本开始和结束周期。
- 深渊、混沌回忆、式舆防卫战等周期玩法及重置时间。
- 前端从 Supabase 读取实时数据。

## 必要配置
GitHub 仓库 Settings → Secrets and variables → Actions → Repository secrets：
- `SUPABASE_URL`
- `SUPABASE_SERVICE_ROLE_KEY`

这两个密钥应由仓库所有者自行设置。Service Role Key 只能用于 GitHub Actions 等可信后端，绝不能写入前端网页。

数据库结构位于 `supabase/schema.sql`。执行同步脚本前需先在 Supabase SQL Editor 执行该文件。
