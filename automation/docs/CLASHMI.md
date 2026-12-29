# Clash Mi 自定义分流（Android / iOS）

适用于在 proxies 中直接提供节点的 Clash 订阅。仅通过 proxy-providers 提供节点的订阅尚未适配。请勿把机场地址发给他人。

1. 在「我的配置」添加自己的机场原始订阅，记下「核心设置 → 覆写」中原先选中的项目。
2. 进入「核心设置 → 覆写 → ＋ → 添加配置链接」，选择 yaml，备注填 SSFJN。复制下面的公开链接。

   https://raw.githubusercontent.com/ssfjn/ssfjn-opclash-ruleset-custom_proxy_group/main/multi-platform-yaml-automation/ClashMi-Override.yaml

3. **导入后先恢复原来的全局覆写选择。** Android 1.0.35 会自动选中新导入项，跟随全局的其他配置也会受到影响。
4. **将「追加覆写」设为「内置-覆写」。** 在「核心设置 → 覆写」找到 SSFJN，点右侧「⋮ → 编辑配置 → 追加覆写」，选「内置-覆写」，点右上角「√」保存。这样应用分流规则后，Clash Mi 会继续应用内置网络设置。若已连接却打不开国内外网站，请先检查这一项。
5. 在「我的配置」中打开目标订阅的菜单，选择「编辑配置 → 核心覆写 → SSFJN」，点对勾保存。检查覆写自己的更新时间间隔，建议每天更新。
6. 连接目标订阅（已连接时先断开再重连），试着打开国内外网站，再检查节点选择、自动选择和地区分组。流量及到期信息由机场返回。节点名称需要匹配筛选条件。规则集由内核按各自间隔刷新。

恢复时把目标订阅的核心覆写改回原值并重新连接。请勿将 Clash Party 的 rule-providers! 写法用于 Clash Mi。

Android 1.0.35 已用模拟订阅测试启动和分组。iOS 使用同一份 YAML，尚未真机验证。
