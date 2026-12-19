### 3. 修改与流转 Issue (`update` / `transition` / `assign`)

如果用户明确要求你更新任务进度或修改任务基本信息，可以使用以下命令：

**更改任务状态 (工作流流转)：**
```bash
# 查看某个任务当前可以流转到哪些目标状态
bsq-jira issue transition YLZHXT-1234 --list

# 执行流转（必需严格按照 --list 中出现的目标状态名称填写）
bsq-jira issue transition YLZHXT-1234 --to "开发中"
bsq-jira issue transition YLZHXT-1234 --to "已完成" --comment "已修复相关问题"
```

**更新基础信息：**
```bash
# 更新摘要或描述
bsq-jira issue update YLZHXT-1234 --summary "新标题" --description "补充描述"

# 更新经办人和优先级
bsq-jira issue update YLZHXT-1234 --assignee "zhangsan" --priority "Highest"
```

**一键指派：**
```bash
# 快捷指派给某个特定人员
bsq-jira issue assign YLZHXT-1234 zhangsan
# 指派给自己 (不接名字默认指派给自己)
bsq-jira issue assign YLZHXT-1234
```

### 4. 查看别名库 (`alias list`)

如果你不确定当前可用的别名，可以一键查询所有别名配置：
```bash
bsq-jira alias list
```
