### 6. 创建 Issue (`issue create` / `issue create-meta`)

在创建任务前，必须使用 `create-meta` 获取项目元数据，严禁凭经验盲猜。

**用法 1：预检项目元数据（查看可选类型、必填字段和组件）**
```bash
# 查看项目支持的 Issue 类型及可用组件
bsq-jira issue create-meta YLZHXT

# 针对特定类型查看必填字段与可写字段
bsq-jira issue create-meta YLZHXT --type "编码任务"
```

**用法 2：创建任务**
```bash
# 创建任务并关联组件（支持传组件中文名称，CLI 会自动转为 ID）
bsq-jira issue create YLZHXT \
  --type "编码任务" \
  --component "08-智慧对账" \
  --summary "优化对账单批量处理性能" \
  --description "详细改造说明..."
```

---

### 7. 上传附件 (`attachment upload`)

用户要求上传文件时，先用 `issue show <KEY>` 核对目标任务及已有附件，再上传指定的本地文件。支持一次传入多个路径（含空格的路径需加引号）：

```bash
bsq-jira attachment upload YLZHXT-1234 './测试报告.xlsx' './错误截图.png'
bsq-jira issue show YLZHXT-1234
```

CLI 复用现有 Cookie 登录，上传前检查全部文件，成功后输出附件 ID、名称及下载地址；使用 `issue show` 复核结果。服务器的附件权限、开关和大小限制仍适用。超时、断连或响应异常时，先查任务附件确认是否已保存，不自动重试，以免重复上传。上传操作不附带备注或状态流转。

---
