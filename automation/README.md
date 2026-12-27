# 自动更新基础设施

本目录包含 Supabase schema 和规范化 JSON 导入器。当前尚未完成三款国服官方公告接口适配，因此工作流在未配置可信数据源时会安全失败，不会生成或发布猜测数据。

## 配置
- 在 Supabase SQL Editor 执行 `supabase/schema.sql`。
- GitHub Actions secrets：`SUPABASE_URL`、`SUPABASE_SERVICE_ROLE_KEY`。
- GitHub Actions variable：`SOURCES_JSON`，仅在对应数据源已经核实并能返回规范化 JSON 后配置。

每个 feed 结构：`{"events":[...],"versions":[...]}`。活动至少需要 `id`、`name`、`category`、`status`；版本至少需要 `id`、`version`、`status`。日期使用带时区的 ISO-8601 字符串。

service-role key 只能保存在 GitHub Secrets，绝不能写入网页。
