# 字段与流转

以下为 YLZHXT 历史样本映射。每次以目标单据的字段名称、类型、可写性和工作流为准。

| 名称 | 历史 ID |
|---|---|
| 需求预估时间 | customfield_11132 |
| 开发预估时间 | customfield_11133 |
| 研发设计说明 | customfield_11145 |
| 影响范围说明 | customfield_11104 |
| BUG类型 | customfield_11202 |
| BUG原因及修改说明 | customfield_11146 |

开发完成日期按名称动态定位。先核对是否由工作流自动记录，不用当天日期补历史记录。字段未返回、值为空、不可编辑分别报告。

## 必填工时核验

- 需求核对需求预估时间，编码任务、工单、Bug 核对开发预估时间。按目标项目实时元数据确认，避免误选同名“预估时间”或测试预估时间。
- 保留已确认的有效值。缺失时依据用户给定或已确认的本单工时，核对正数、单位和字段格式（如 4h）。不直接汇总子任务填入需求，不把评论、描述或完成日期当作字段已填的证据。
- 获授权后按可编辑字段或当前流转页填写，再回读核对。若仅“开发中”动作可填且已过该阶段，报告补录限制，不回退状态。
- 实际耗时另查工作日志和耗费时间。明确要求登记实际工时时核对工作日期、本人工时和已有记录，防止重复登记，禁止用预估值代填实际耗时。

## 读取与预检

先看本机 CLI 帮助。当前 issue show 展示不全，issue update 不支持任意自定义字段。可在 bsq-jira 所用的 Python 环境复用已配置的客户端，以下为只读示例，key 取已核实单号。

```python
from jira_cli.client import JiraClient
from jira_cli.config import load_config

cfg = load_config()
client = JiraClient(cfg["url"], cfg["username"], cfg["password"])
path = f"/issue/{key}"
issue = client._request("GET", path, params={"expand": "names,changelog"})
edit = client._request("GET", path + "/editmeta")["fields"]
actions = client._request("GET", path + "/transitions",
                          params={"expand": "transitions.fields"})["transitions"]
```

核对 names、fields、历史分页、目标动作的 to.name 和 fields。逐字段检查 required、schema、operations、allowedValues。选项按返回的 ID 和结构提交。认证失效停止并提示用户运行 bsq-jira config init。禁止输出凭据、Cookie 或完整敏感响应。

## 写入与复核

1. 按[收尾预览](preview.md)核对用户确认的单号、字段值、评论正文和流转动作。确认全部授权动作可行。写前重读，保留原文和他人内容，按段合并，忽略已有相同内容。若相关字段、评论或状态变化，暂停写入，重新比对并展示差异，再次确认。无法确定的冲突不覆盖。
2. 普通可编辑字段用 client.update_issue(key, fields)，fields 仅含获授权且有变化的字段。仅在流转页可写的字段须同时获得流转授权，不能用描述或评论代填。
3. 只加评论用 `bsq-jira comment add <KEY> --body "<正文>"`。流转先用 `bsq-jira issue transition <KEY> --list` 核实，再用 `bsq-jira issue transition <KEY> --to "<目标状态>"`，同时获评论授权可附加 --comment，避免重复发送。
4. 需要随流转提交字段时，改用客户端 POST /issue/{key}/transitions，JSON 中 transition.id 取目标动作 ID，fields 仅含该动作允许且获授权的字段。如同时写评论，使用 update.comment 数组中的 add.body。不要再执行同一 CLI 流转。缺必填值、权限或目标动作时报告阻塞，不绕过流程。
5. 重新查询 issue show、专用字段及 comment list，分别核对工时、BUG类型、字段全文、评论是否唯一新增、最终状态、完成日期和经办人变化。超时或部分失败先回读，禁止盲目重试。已达目标状态时跳过流转。
