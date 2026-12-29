# Shadowrocket 小火箭（iPhone / iPad）

[下载公开分流配置](https://raw.githubusercontent.com/ssfjn/ssfjn-opclash-ruleset-custom_proxy_group/main/multi-platform-yaml-automation/Shadowrocket.conf)

1. 在「首页」保留自己的机场订阅。尚未添加时，点「＋」，类型选择 Subscribe，粘贴机场提供的小火箭订阅地址。先确认节点可用。流量和到期时间由机场返回。
2. 在「配置」记下原来使用的配置，再点「＋」下载下方公开地址。请勿把机场链接填在这里，也不要把本配置当作节点订阅。

   ```text
   https://raw.githubusercontent.com/ssfjn/ssfjn-opclash-ruleset-custom_proxy_group/main/multi-platform-yaml-automation/Shadowrocket.conf
   ```

3. 下载后选择 Shadowrocket.conf 并启用。在首页将「全局路由」切到「配置」，重新连接。无需安装证书或开启 HTTPS 解密。
4. 打开代理分组，检查「节点选择」「自动选择」「奈飞视频」「Tik Tok」「Google TV」。正则会匹配本机可用节点，多个机场的节点可能同时出现。香港自动选择排除 IEPL、高倍率及 emby 等名称。若无匹配节点，请在「节点选择」中手动选择可用节点，检查机场命名和地区覆盖。
5. 在「设置 → 自动更新」分别设置订阅和配置，建议订阅每小时、配置每天更新。允许 iOS 后台 App 刷新。后台更新实际时间由系统调度。手动更新主配置可能覆盖本地改动。

## 首次验证与回退

先在同一网络下比较旧配置和新配置。确认订阅仍显示节点，规则集均能更新。分别访问国内网站、Google 和自定义列表中的网站，在「数据」请求记录检查命中的策略和实际节点。若连接异常，切回原配置及原全局路由，重连即可，保留机场订阅。反馈问题时请遮挡订阅链接和节点凭据。

## 兼容说明

主配置由根目录 INI 生成。保留原有组和规则顺序，使用 select、url-test 及 policy-regex-filter。测速间隔和容差沿用 INI。没有修改系统 DNS 或植入节点。自建规则包含 USER-AGENT，HTTPS 下部分请求头和路径可能不可见。台湾列表目前只有 USER-AGENT。

兼容副本位于 generated/shadowrocket，每份在首行记录来源。IPv6 网段使用 IP-CIDR。Spotify、TikTok 及 ProxyMedia 中 5 条 Android 包名规则仅作注释保留，iOS 不按这些包名分流。仍使用相应域名规则。其他未知规则类型会使生成失败。第三方原始列表直接引用时可能随上游变化。

自动测试覆盖结构与筛选逻辑，不能替代 iPhone 上的导入、测速和请求命中验证。
