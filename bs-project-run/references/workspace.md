## 两种配置模式

### 工作区模式

使用 --workspace <directory>、BS_JAVARUN_WORKSPACE 或工作区根目录的 javarun 时，配置目录严格为目标目录下的 .bs-java-run。工作区读取不到配置时直接失败，不回退工具目录配置。

```bash
bs-java-run workspace init /path/to/aggregate
cd /path/to/aggregate

./javarun doctor
./javarun update
./javarun update --configure
./javarun update --configure --replace-all
./javarun status
./javarun up <service> --env <env> --yes
./javarun smoke <service> --env <env> --build
```

workspace init 会扫描直接的 Maven server 项目，交互收集运行环境、Nacos、登录接口和可用用户；密码无回显。它生成 javarun、.bs-java-run/JAVARUN.md、私有配置模板、清单和忽略规则。doctor 只校验 Java、Maven、配置和构建产物，缺少 WAR 只告警，不构建、不启动、不修改文件。

workspace update 重新扫描服务并刷新托管配置。update --configure 先备份共享和私有配置，展示已脱敏差异后原子写入；默认按名称合并，未录入的环境和账户保留。只有 --replace-all 才删除未重新录入的环境或账户，并要求交互式二次确认。smoke 会真实启动服务，默认只回收本次启动实例；只有明确指定 --keep-running 才保留。

工作区默认把日志放在 .bs-java-run/logs，把 PID 放在工作区运行目录，把历史放在 .bs-java-run/history。生成的 javarun 记录了 CLI 路径；路径失效时用可用的 bs-java-run 重新执行 workspace init 或 workspace update。

### 普通工具模式

未指定工作区时才读取工具目录 JAVARUN.md 和 JAVARUN.local.md。普通模式的历史没有持久化工作区时只保存在当前进程内，后续 CLI 不能查询。不要把工作区模式误写成会回退工具目录。
