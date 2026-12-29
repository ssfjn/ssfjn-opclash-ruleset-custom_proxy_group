# CMFA 离线配置生成器

[在线生成](https://ssfjn.github.io/ssfjn-opclash-ruleset-custom_proxy_group/) · [离线版](https://ssfjn.github.io/ssfjn-opclash-ruleset-custom_proxy_group/CMFA-Offline.html)

建议先在网页右上角下载单文件离线版，再断网打开，输入 HTTPS 机场地址。生成的 YAML 含私人链接，请勿上传。导入 CMFA 后保留原订阅查看套餐信息。更新策略组时重新下载最新版本。

在仓库根目录执行 `node automation/web/build.mjs`，输出到 `_site`。安装 Playwright 并准备 Chrome 后执行 `node automation/web/test.cjs`，可追加线上页面 URL 复测。测试只使用虚构地址。发布流程仅上传生成的两份 HTML。
