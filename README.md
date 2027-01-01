**机场订阅自动转换分流规则离线 YAML 生成器**

<https://ssfjn.github.io/ssfjn-opclash-ruleset-custom_proxy_group/>

个人自用的分流代理规则集

不需要太多的规则，用了ACL4SSR的默认配置加上了奈飞（选定新加坡节点走自动测速匹配规则）、Tik Tok MetaQuest以及一些个人零散需要用到的网址

目前已经适配OpenClash、Clash Party、Clash Mi、Clash Meta for Android 等Clash系软件，实现一些自动化功能：机场订阅链接输入，自动生成yaml文件

## 各平台配置

| 客户端 | 配置文件 | 使用说明 |
| --- | --- | --- |
| OpenClash | [主配置](https://raw.githubusercontent.com/ssfjn/ssfjn-opclash-ruleset-custom_proxy_group/main/multi-platform-yaml-automation/OpenClash-Custom.yaml) | 搭配路由器本地覆写 |
| Clash Party · Windows / macOS | [远程覆写](https://raw.githubusercontent.com/ssfjn/ssfjn-opclash-ruleset-custom_proxy_group/main/multi-platform-yaml-automation/ClashParty-Override.yaml) | [保留机场订阅和流量信息](automation/docs/CLIENTS.md) |
| Clash Mi · Android / iOS | [远程覆写](https://raw.githubusercontent.com/ssfjn/ssfjn-opclash-ruleset-custom_proxy_group/main/multi-platform-yaml-automation/ClashMi-Override.yaml) | [绑定到指定订阅](automation/docs/CLASHMI.md) |
| Shadowrocket · iOS | [远程分流配置](https://raw.githubusercontent.com/ssfjn/ssfjn-opclash-ruleset-custom_proxy_group/main/multi-platform-yaml-automation/Shadowrocket.conf) | [机场订阅与分流配置分开设置](automation/docs/SHADOWROCKET.md) |
| Clash Meta for Android | [本地模板](https://raw.githubusercontent.com/ssfjn/ssfjn-opclash-ruleset-custom_proxy_group/main/multi-platform-yaml-automation/ClashMeta-Custom.yaml) | [打开离线生成器](https://ssfjn.github.io/ssfjn-opclash-ruleset-custom_proxy_group/) |
| Clash Party · 备用方案 | [主配置](https://raw.githubusercontent.com/ssfjn/ssfjn-opclash-ruleset-custom_proxy_group/main/multi-platform-yaml-automation/ClashParty-Custom.yaml) · [本地覆写示例](https://raw.githubusercontent.com/ssfjn/ssfjn-opclash-ruleset-custom_proxy_group/main/multi-platform-yaml-automation/ClashParty-Airport.example.yaml) | [本地填写机场链接](automation/docs/CLIENTS.md) |

所有平台文件集中在 [multi-platform-yaml-automation](multi-platform-yaml-automation/) 中。旧订阅或覆写地址请在 `/main/` 后加上 `multi-platform-yaml-automation/`，文件名保持不变。私人机场地址和规则列表地址无需调整。

## [下载最新 YAML 发行版](https://github.com/ssfjn/ssfjn-opclash-ruleset-custom_proxy_group/releases/latest)

[通用 Mihomo 版](https://github.com/ssfjn/ssfjn-opclash-ruleset-custom_proxy_group/releases/latest/download/ClashMeta-Custom.yaml) · [OpenClash 路由器版](https://github.com/ssfjn/ssfjn-opclash-ruleset-custom_proxy_group/releases/latest/download/OpenClash-Custom.yaml)

任选一份下载，在本地把 `https://subscription.invalid/replace-locally` 替换为自己的机场 Clash 订阅链接，用英文双引号包住完整地址，保存后从文件导入。不要分享填好订阅的 YAML。请勿把下载地址直接用作私人订阅。

仅在新增、删除或替换规则集，调整策略组、匹配顺序、分流目标或其他 YAML 配置时发布新版。只增删已有 LIST 中的域名或 IP 时，规则照常更新，不另发版。手动运行发行流程也会检查差异。

新版附件使用固定规则地址。已下载的旧版 OpenClash 附件若引用 `generated/24位哈希.list`，仍会读取旧快照，请在下次结构变更发版后重新下载。使用本地文件时，策略组和规则顺序的变更也需要重新下载导入。



## OpenClash 原生配置

生成器读取 `ssfjn-opclash-ruleset-custom_proxy_group.ini` 和从 `OpenClash-Custom-20261203.yaml` 派生的脱敏模板。生成文件为 `multi-platform-yaml-automation/OpenClash-Custom.yaml`。DNS 和 TUN 仍由 OpenClash 管理，路由器原有的 DNS 与 AdGuard Home 设置继续在 OpenClash 中维护。

### 兼容处理

- 原始 INI 与 LIST 不变。仅对六份自建列表中已确认的文件名与 USER-AGENT 原文组合排除一次，并输出行号。其他不支持的语法仍阻止发布。自建副本按内容命名，放在 generated/ 下，与主配置一起提交。保留旧副本供回滚。
- 台湾节点列表目前仅含一条 USER-AGENT。过滤后为空时省略该规则集及引用，保留 Google TV 组。增加域名后下次生成自动恢复原位置。
- ACL4SSR ProxyMedia.list 继续使用作者原始链接，每 86400 秒更新。仅在构建检查时对已知 Amazon 视频 URL-REGEX 放行一次。运行时 Mihomo 可能警告并跳过它，路径分流不生效。未将整个 Amazon 站点加入分流。
- Spotify 和 OpenAI 沿用基准中的 Clash 源映射。
- 正式版需先将 generated/ 和 YAML 一起发布到指定仓库 main。未发布时可在下方生成命令追加 --inline-local 并使用单独文件名，将自建副本内嵌。试用版自建规则随主配置更新，其余远程源仍需联网。

### 本地生成与验证

需要 Python 3.12 和 Mihomo。请在仓库根目录运行。

```sh
python -m pip install -r automation/requirements.txt
python -m unittest discover -s automation/tests -v
python automation/scripts/generate_yaml.py --probe probe.yaml --output OpenClash-Custom.candidate.yaml
mihomo -t -f probe.yaml
mihomo -t -f OpenClash-Custom.candidate.yaml
```

- 策略组支持 `select`、`url-test`、`[]静态出口`、一个节点筛选表达式，以及可选的 `exclude-filter=表达式`。筛选也可写作 `filter=表达式`。静态出口按 INI 顺序列出，第一项保留为默认首选。香港和 Emby 的小数点保持基准 YAML 的字面匹配。
- URL 测试组沿用模板中声明的公开测速地址。INI 中的 `300,,50` 表示间隔 300 秒、默认超时、容差 50 毫秒。机场 provider 更新间隔为 3600 秒，远程规则 provider 为 86400 秒。
- 规则源支持公开 GitHub 文件链接和 Raw 链接。按文件内容区分 `classical`、`domain`、`ipcidr` 与 `text`、`yaml`、`mrs`。多次引用同一源共用 provider，各条 `RULE-SET` 继续按 INI 顺序匹配。
- GitHub Actions 在 `main` 的 INI 或根目录 LIST 有变更时运行，也可在 Actions 页面选择 **Generate OpenClash YAML → Run workflow** 手动运行。工作流使用临时候选配置，测试和 Mihomo 验证通过后才提交 YAML。自动提交只包含生成的 YAML 与兼容副本，且推送使用普通快进检查。仓库的工作流权限和分支保护须允许该机器人提交。

### 在 OpenClash 注入私人订阅

发布成功后，在 OpenClash 的配置订阅中使用仓库的 Raw YAML，并将配置命名为 `OpenClash-Custom.yaml`。在 **覆写模块** 新建本地文件模块，启用它，并将作用范围只设为这个配置。模块内容如下，占位地址只在路由器上的本地模块里换为 Clash/Mihomo 兼容的私人订阅地址。

```ini
[Overwrite]
ruby_map_edit "$CONFIG_FILE" "['proxy-providers']" "Airport" "['url']" 'https://subscription.invalid/replace-locally'
```

首次切换前备份原配置及覆写目录。保存模块并重启 OpenClash，在面板确认 `Airport` 有节点、各测速组可以工作，并测试 AdGuard Home 的解析。更新一次 YAML 再重启，复查节点仍可刷新。公开 YAML 每次更新会继续包含占位 URL，路由器在启动时对运行配置应用本地覆写。私人 URL 留在路由器的本地模块中，勿贴到 GitHub、终端日志或截图。该模块的配置范围、语法和启动行为可查阅 [OpenClash 官方覆写模块文档](https://github.com/vernesong/OpenClash/blob/master/.github/skills/openclash-user-guide/16-overwrite-module-format.md)。

### 回滚

路由器上切回独立保存的 `OpenClash-Custom-20261203.yaml`，再重启 OpenClash。新模块只绑定新配置，原配置仍使用自己的订阅设置。需要回退仓库产物时，从上一条已验证提交恢复 `multi-platform-yaml-automation/OpenClash-Custom.yaml` 并单独提交。若 INI 也需要回退，应同时还原 INI 后重新验证。此前 YAML 引用的远程规则地址可能会继续更新，因此回滚 YAML 只恢复配置引用；如需复现某个时间点的远程规则，还需要单独的规则快照。

### 首次发布与检查范围

基准仓库提交为 f66e55f。请勿直接订阅模板或测试样例。将工作流合入 main，首次手动运行。成功后订阅 [主配置](https://raw.githubusercontent.com/ssfjn/ssfjn-opclash-ruleset-custom_proxy_group/main/multi-platform-yaml-automation/OpenClash-Custom.yaml)，关闭第三方转换，保留原配置作为独立回退项。

测试使用 automation/tests/baseline.ini 固定历史输入，实际生成始终读取根目录 INI。probe.yaml 将文本和 YAML 规则转为内联条目，便于内核发现远程规则解析警告。MRS 只检查压缩头、类型和条目计数，未逐条验证。两次内核检查都需无警告。手工验证成功后才将候选文件更名为正式文件。公开配置继续引用动态上游，验证只覆盖构建当时的内容。

请勿把真实订阅填入仓库内任何文件。路由器本地覆写模块应单独备份并限制访问。未在实机验证本地模块前请保留原配置。回滚时先停用新订阅的自动更新和新覆写模块，再切回原配置。

## 隐私与安全

**私人机场地址只填在自己的设备上。** 下载的 YAML 含完整订阅链接，请勿上传、分享、提交到 Git 或放进公开同步目录。分享截图前遮挡二维码、节点、订阅链接及控制面板密钥。离线生成器可先下载，断网后再填写。公开规则源可看到请求的出口 IP。

路由器版默认允许局域网访问。请用防火墙限制访问范围，勿将代理端口、控制面板映射到公网。普通客户端优先选择关闭局域网共享的通用版。

### 给仓库维护者

克隆后先阅读 `automation/hooks/pre-commit`，确认没有其他现用钩子，再在仓库根目录执行以下命令。需要 Python 3.10 或更高版本。

```sh
git config --local core.hooksPath automation/hooks
git hook run pre-commit
```

钩子扫描实际暂存内容。若发现敏感信息，先取消对应文件的暂存，清理凭据后重新暂存。已跟踪文件不受 .gitignore 保护。GitHub 网页提交不经过本地钩子。Actions 在提交之后运行，不能撤回已公开的信息。若发生误传，请先撤销并更换相关凭据，再检查历史提交、日志、附件与缓存。

Privacy audit 对推送、拉取请求和每日任务执行检查。手动和每日任务额外检查 19 个上游规则源。下载失败、异常格式、来源增减或条目数变化超过 50% 且超过 3 条时提示人工复核。数量检查无法识别所有内容篡改。复核后可运行 `python automation/scripts/check_upstreams.py --record` 并检查基线差异。不要在日志或问题反馈里粘贴私人配置。
