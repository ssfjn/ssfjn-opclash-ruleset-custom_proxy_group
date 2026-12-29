# Android、Windows 和 macOS 使用说明

| 设备 | 主配置 | 自动更新范围 |
|---|---|---|
| 安卓 CMFA | [下载 ClashMeta-Custom.yaml](https://raw.githubusercontent.com/ssfjn/ssfjn-opclash-ruleset-custom_proxy_group/main/multi-platform-yaml-automation/ClashMeta-Custom.yaml) | 运行期间更新节点和已引用的规则。策略组或规则顺序改变后重新导入 |
| Clash Party 桌面版 | [订阅 ClashParty-Custom.yaml](https://raw.githubusercontent.com/ssfjn/ssfjn-opclash-ruleset-custom_proxy_group/main/multi-platform-yaml-automation/ClashParty-Custom.yaml) | 开启订阅自动更新后可同步主配置、节点和规则 |

两份文件都只含无效占位地址。每个人使用自己的、能返回 Mihomo 兼容节点的订阅。不要公开填入真链接的文件、日志或截图。手机和电脑均无需 Root、插件或第三方订阅转换。配置默认关闭局域网共享。应用内的网络设置可能覆盖 YAML。

## Clash Meta for Android

1. 用浏览器保存上表中的安卓文件。若页面显示文字，长按下载链接并选择保存链接。先把文件复制到自己的本地目录。
2. 在手机本地文本编辑器中找到 proxy-providers 下的 Airport，只替换 url 双引号中的 https://subscription.invalid/replace-locally（没有引号时给新地址加英文双引号）。保留原有缩进。不要上传到在线 YAML 编辑器。
3. 打开 CMFA，进入配置，点加号选择从文件导入，选择改好的文件并保存。不要把上面的公共 URL 当作手机主订阅，否则会重新下载占位地址。
4. 选择新配置并启动，确认节点及策略组，运行一次延迟测试。以后换机场就在自己的本地副本里改链接并重新导入。若手机限制后台运行，更新可能推迟到下次启动。

## Clash Party（Windows 和 macOS）

1. 在订阅管理中添加远程订阅，粘贴下面的链接，建议设置每日更新。先不切换。

   https://raw.githubusercontent.com/ssfjn/ssfjn-opclash-ruleset-custom_proxy_group/main/multi-platform-yaml-automation/ClashParty-Custom.yaml

2. 下载 [本地覆写示例](https://raw.githubusercontent.com/ssfjn/ssfjn-opclash-ruleset-custom_proxy_group/main/multi-platform-yaml-automation/ClashParty-Airport.example.yaml)，另存为 Airport.local.yaml。在本地将占位地址替换成自己的机场地址。仅替换 URL，保留双引号。不要用远程 URL 订阅这份覆写文件。
3. 打开「覆写」，导入刚保存的本地 YAML。回到「订阅管理」，目标订阅右上角「…」→「编辑信息」→「覆写」，只给这一个订阅关联该文件。**保持「全局启用」关闭**，避免影响其他订阅。桌面端使用普通 YAML，不加 OpenClash 的 [YAML] 段头。
4. 保存并应用后查看 Airport 的节点，更新一次主订阅并检查节点是否仍能刷新。若客户端在导入阶段就拒绝占位地址，可先下载桌面主配置，在本地替换地址，再按本地配置导入。此时主配置需手动更新。

参考 [Clash Party 官方覆写说明](https://clashparty.org/docs/guide/override) 和 [YAML 合并规则](https://clashparty.org/docs/guide/override/yaml)。

## 更新与回退

- 节点提供者间隔 3600 秒，远程规则 86400 秒，测速 300 秒。定时取决于客户端正在运行及网络可达。首次加载需要能访问 GitHub Raw。
- 自建固定入口位于 generated/ 下，依次为 custom-cn、taiwan、metaquest、non-hk、emby、custom-overseas，扩展名为 .list。原始列表只在根目录维护。空台湾列表用永不匹配的 DOMAIN-REGEX,^a^ 保留入口，新增域名后下一次生成会替换它。原来的六条 USER-AGENT 不参与分流。上游 ProxyMedia 的 Amazon URL-REGEX 仍由内核跳过。
- 原 OpenClash 工作流成功后独立触发 Publish CMFA and Clash Party，也可在 Actions 手动运行。脚本只写入两个客户端配置和固定列表，保留原 OpenClash 的哈希文件。不要手动改生成文件。新工作流失败时上次客户端产物保留。可从历史提交恢复两个主配置及其固定列表，后续生成前还需修正源输入。
- 切换前保留原有客户端配置。出现问题时切回原配置，桌面端取消对新订阅的覆写绑定。不要删除本地私人链接备份。

## 开发验证

在仓库根目录使用 Python 3.12 和 automation/requirements.txt 依赖运行以下命令。输出放到仓库外的临时目录。probe.yaml 只供测试，不能作为订阅。

~~~sh
python -m unittest discover -s automation/client_tests -v
python -m automation.scripts.generate_clients --out ../client-build
~~~

## Clash Party 另一种用法：机场主订阅显示套餐用量

适用于直接提供 proxies 节点列表的 Clash/Mihomo 机场订阅。仅提供 proxy-providers 或纯节点链接的订阅请继续用上方主配置方案。两种方式选一种即可。

1. 在订阅管理中添加机场原始 Clash 订阅，或使用已有的机场订阅。流量卡片由机场返回的 Subscription-Userinfo 响应头提供。若机场没有返回相应字段，覆写无法补出流量或到期日。
2. 在「覆写」页面导入以下公开地址，确认文件类型为 YAML。**「全局启用」保持关闭即可。** 完成第 3 步的单独绑定后，这份覆写就会对目标订阅生效。打开此开关会让其他订阅也套用同一套分流规则。切勿在这个输入框粘贴私人链接。

   https://raw.githubusercontent.com/ssfjn/ssfjn-opclash-ruleset-custom_proxy_group/main/multi-platform-yaml-automation/ClashParty-Override.yaml

3. 在机场主订阅右上角「… → 编辑信息 → 覆写」选择刚导入的远程覆写。只给目标机场绑定，不要叠加 Private-Airport 或其他修改策略组的覆写。保存并应用前先备份当前设置。
4. 给机场主订阅开启自动更新，例如每 60 分钟刷新节点和套餐信息。规则文件按 86400 秒更新。修改 INI 策略组或顺序后，在覆写页刷新远程文件并重新应用，机场主订阅的更新开关不保证同步覆写。

此文件是 Clash Party 专用补丁，不能单独导入为主订阅。它保留机场节点和本地网络设置，替换策略组、分流规则及规则提供者。使用 include-all-proxies 筛选内嵌节点，机场原有的分流策略会被替换。解除绑定、保存并重新应用即可恢复机场原始策略。节点名应与分组筛选条件匹配，且不能与组名重名。

客户端工作流成功后，Generate Clash Party override 从已经发布的桌面 YAML 单独生成覆写。验证失败保留上一版。也可手动运行。
