# zzq-agent-skills

张政卿 ([@IrisPaoPao](https://github.com/IrisPaoPao)) 个人维护的 Claude Code Skills 集合，面向内部 BS（百胜）开发工作流。

每个 skill 是一个独立子目录，包含 `SKILL.md`（必需）和可选的 `references/` `agents/` 等资源。Claude Code 会读取 `SKILL.md` 头部的 YAML frontmatter 决定何时触发，再按需加载子文件。

## 安装

### 安装单个 skill

```bash
git clone https://github.com/IrisPaoPao/zzq-agent-skills.git
cp -r zzq-agent-skills/<skill-name> ~/.claude/skills/
```

### 安装全部（符号链接）

```bash
git clone https://github.com/IrisPaoPao/zzq-agent-skills.git ~/.claude/skills-zzq
ln -s ~/.claude/skills-zzq/* ~/.claude/skills/
```

> 也可配合 [skillshare](https://github.com/anomalyco/skillshare) 跨工具同步（Claude Code、Cursor、OpenCode 等）。

下次开新会话，Claude Code 会自动加载并按 description 触发。

## 当前 skills

### 数据库操作

| Skill | 用途 |
|---|---|
| [bs-database-query](./bs-database-query/) | 使用上游 usql 查询数据库并执行已授权的增删改、建表/改表；核对环境、连接、表归属及事务行为，IRIS 通过 ODBC 接入。替代旧 bs-jdbc-query。 |

同步时删除旧 `bs-jdbc-query` 安装入口，再安装 `bs-database-query`；相关业务 Skills 一并同步。

### 数据库脚本

| Skill | 用途 |
|---|---|
| [bs-database-script-generator](./bs-database-script-generator/) | 在 saas-database / tax-database 仓库生成 Groovy Flyway 迁移脚本（行业 TDSQL + Oracle 双版本、运营仅 MySQL/`_TDSQL_`、命名规则、序号递增、SQL → Groovy 幂等包装、方言转换） |
| [bs-database-script-organizer](./bs-database-script-organizer/) | 在 saas-database 仓库整理与归档脚本（复刻 数据库脚本工具.exe），校验语法与分表规则、自动转换多方言、编排 Flyway 版本递增序号、更新 schema_version 并归档到 backup/ |
| [bs-database-script-verifier](./bs-database-script-verifier/) | 在 saas-database 固定验证库执行并验收 Flyway 迁移脚本（行业 MySQL+Oracle / 运营 MySQL），执行前只读防跳过核查、工作区切换执行后立即还原配置 |

### 菜单管理

| Skill | 用途 |
|---|---|
| [bs-menu-create](./bs-menu-create/) | 创建/新增运营平台菜单，按同级数据生成纯 SQL，支持分类菜单、叶子菜单、按钮权限、多模板和重复检测 |
| [bs-menu-export](./bs-menu-export/) | 从已核对的运营平台数据库导出已存在菜单的 auth_temp_* 全链路脚本 |

### OpenAPI 配置

| Skill | 用途 |
|---|---|
| [bs-openapi-config-studio](./bs-openapi-config-studio/) | 通过 Config Studio 创建、校验、原生导出，并在授权后安装和验证 BS OpenAPI 全局配置包 |

### 开放接口调试

| Skill | 用途 |
|---|---|
| [bs-api](./bs-api/) | 通过 bsq-api CLI 调用博思开放平台 / 行业应用 V2.0 加密接口，支持连接导入、接口发现与模板拉取、电子凭证开具/查询/作废/下载与报文加解密 |

### 数据网关

| Skill | 用途 |
|---|---|
| [bs-gateway-scene-sql-generator](./bs-gateway-scene-sql-generator/) | 在 saas-data-gateway 仓库由 groovy 采集脚本生成场景注册 SQL（gwb_scene + gwb_scene_capacity_relation + gwb_context_param），含库内最大 scene_id 查询与工作区预定号扫描的 pre-flight 校验 |
| [bs-gateway-dirty-data-cleaner](./bs-gateway-dirty-data-cleaner/) | 数据网关 saas-data-gateway 采集任务脏数据清理 + 重采进度重置（TDSQL 逻辑表名路由、删除顺序 item→session→batch→data→index、雪花 id 精度陷阱） |

### 对账数据

| Skill | 用途 |
|---|---|
| [bs-reconciliation-data-cleaner](./bs-reconciliation-data-cleaner/) | 对账业务 saas-reconciliation-business 按主题清理对账数据（按月物理分表逐月删 rec_recon_result/check_data/recon_susp + 任务/进度/日志 + 疑点处理/关联，重置 rec_suspicious_strategy.progress_date） |

### 本地开发运维

| Skill | 用途 |
|---|---|
| [bs-grafana](./bs-grafana/) | 通过 Grafana API 按微服务报错或附件追踪 Loki 日志，并在已确认的 MySQL 数据源按名称查询单位 |
| [bs-project-run](./bs-project-run/) | 启动、停止、重启、登录或验证由 bs-project-tools/bs-java-run 管理的本地 BS Java 服务（端口检查、token 刷新、进程/日志排查） |
| [bs-jenkins-cli](./bs-jenkins-cli/) | 通过 bsq-jenkins CLI 触发和查看 Jenkins 构建（tax-jenkins / saas-jenkins），无需打开浏览器 |
| [bs-jira-query](./bs-jira-query/) | 通过 bsq-jira CLI 全生命周期管理 Jira 任务（查询详情、修改状态、指派人员、编辑字段），并提供原生、免浏览器登录的附件安全下载能力 |
| [bs-jira-task-split](./bs-jira-task-split/) | 将 Jira 需求按业务功能和前后端归属拆成可执行任务，核对工时预算，并在授权后创建及关联任务 |
| [bs-jira-finish](./bs-jira-finish/) | 按需求、编码任务、工单和 Bug 整理提测字段、处理备注，检查遗漏并按授权执行收尾 |

### 发版流程

| Skill | 用途 |
|---|---|
| [bs-tax-bugfix-release](./bs-tax-bugfix-release/) | 在 tax 项目中针对线上已发布版本修 bug 并发版：从 tag 拉修复分支、递增版本号、改代码、打 tag 发布，内建切分支防丢文件、提交防误带、发版前版本占用检查等踩坑兜底 |

## 目录结构

```
zzq-agent-skills/
├── <skill-name>/
│   ├── SKILL.md          # 必需，frontmatter + 指令正文
│   ├── references/       # 可选，按需加载的细节文档
│   └── agents/           # 可选，子 agent 配置
├── docs/                 # 规划与设计文档（OpenSpec 等）
└── README.md
```

## 维护

每个源 skill 目录下的 `SKILL.md` 是维护入口，安装副本同步后才会在新任务生效；`references/` 是按需加载的细节文档。改动 skill 后：

```bash
# 在本仓库维护，校验后由用户同步安装副本并在新任务验证触发。
# 仅在用户明确要求提交/推送时，遵循 AGENTS.md：
git status --short --branch
git pull --ff-only
git add -- <本次任务文件>
git diff --cached
git commit -m "chore: 优化技能流程"
# 核对目标远端与分支后再按授权推送。
```

## 许可

仅个人使用与团队内分享，无明确开源许可。

## 跨工具工作流

| Skill | 适用任务 |
| --- | --- |
| [bs-environment-resolver](bs-environment-resolver/SKILL.md) | 运行实例、Nacos 与数据库映射 |
| [bs-e2e-verifier](bs-e2e-verifier/SKILL.md) | HTTP、业务数据和下游结果验证 |
| [bs-release-check](bs-release-check/SKILL.md) | 只读核对发布版本、脚本和构建证据 |
| [bs-log-diagnosis](bs-log-diagnosis/SKILL.md) | 串联异常、实例版本与源码历史 |

聚合工作区可使用相邻工具仓库的 `bsq-doctor skills` 检查安装差异。同步使用 Skill 声明名，例如 `bsq-doctor sync bsq-jira-query` 仅预览。
