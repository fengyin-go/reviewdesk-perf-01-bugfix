# AI 代码规范审查台

AI 自动检测代码规范问题并标注严重度，支持审查批次管理与修复建议追踪。

界面使用 Vue 3 + Vite + TypeScript，服务使用 FastAPI（Python）。
两边各自独立启动，前端 dev server 已关掉自动打开页面，启动后按终端打印的地址手工打开。

## 目录结构

```text
.
├── frontend/                 Vue 3 + Vite + TypeScript 前端
│   ├── src/views/WorkbenchView.vue|tsx  全部模块共享工作台
│   ├── src/data/modules.ts              18个业务模块配置
│   ├── src/api/              统一请求封装
│   └── vite.config.ts        dev server 配置（open: false）
├── backend/                  FastAPI（Python） 后端
│   ├── app/routers/resource.py  通用查询/导出/登记/动作接口
│   ├── app/services/<key>.py    每个模块独立领域逻辑
│   ├── app/services/base.py     共享服务骨架
│   └── app/store.py          内存数据仓库与示例数据
├── .gitignore
└── docker-compose.yml
```

## 启动

### 后端

```bash
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
./run.sh
```

健康检查：`curl http://127.0.0.1:8000/api/health`

### 前端

```bash
cd frontend
npm ci
npm run dev
```

前端默认监听 `http://127.0.0.1:5173/`，dev server 不会自动打开浏览器，
需要自己访问。`/api` 由 vite 代理到后端 `http://127.0.0.1:8000`。

## 业务模块

| 模块 | 目录 | 业务对象 | 主要字段 |
| --- | --- | --- | --- |
| 代码登记 | `code_entry` | 代码登记 | 仓库地址、分支名称、提交日期 |
| 规范字典 | `norm_dict` | 规范字典 | 规范名称、适用范围、严重等级 |
| 审查规则 | `review_rule` | 审查规则 | 规则名称、适用语言、规则说明 |
| 问题标注 | `issue_mark` | 问题标注 | 文件路径、行号范围、问题类型 |
| 审查记录 | `cr_review_log` | 审查记录 | 审查编号、审查人员、审查日期 |
| 审查批次 | `review_batch2` | 审查批次 | 批次编号、进入日期、仓库范围 |
| 修复建议 | `fix_suggest` | 修复建议 | 问题编号、修复方案、预计影响 |
| 严重度分级 | `severity` | 严重度分级 | 分级名称、判定标准、响应时限 |
| 规范版本 | `norm_ver` | 规范版本 | 版本编号、生效日期、变更说明 |
| 合规检查 | `compliance2` | 合规检查 | 检查项名称、合规结果、检查日期 |
| 审查统计 | `review_stat` | 审查统计 | 统计周期、问题分布、修复比例 |
| 代码比对 | `diff_compare` | 代码比对 | 原代码号、新代码号、差异摘要 |
| 归档管理 | `archive2` | 归档管理 | 归档编号、归档日期、审查范围 |
| 通知模板 | `notify_tmpl2` | 通知模板 | 模板名称、通知类型、触发条件 |
| 访问控制 | `priv_cfg` | 访问控制 | 角色名称、模块范围、数据边界 |
| 操作日志 | `cr_audit_log` | 操作日志 | 操作用户、操作模块、操作时间 |
| 规则发布 | `rule_publish` | 规则发布 | 发布说明、审核人员、回退版本 |
| 指标看板 | `kpi_dash` | 指标看板 | 指标名称、当前数值、对比基线 |

## 约定

- 全部模块共享`frontend/src/views/WorkbenchView.vue|tsx`和一套资源路由。
- 各模块的校验和状态流转位于对应的服务文件中。
- 列表接口统一返回 `{ items, total, page, size }`，动作接口统一返回 `{ ok, message }`。
- 状态流转只允许在 `app/services` 里改，路由层不做业务判断。

## 工作台使用

分类器在本机用带标签的反馈样本构建 TF-IDF 向量，按余弦相似度寻找邻近样本。样本不足或类别分数接近时转人工复核，复核记录会进入后续预测。无需模型密钥。
