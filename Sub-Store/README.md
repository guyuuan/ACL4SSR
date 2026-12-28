# 在 Sub-Store 中使用 ACL4SSR

每份模板与 [master 中的 INI](https://github.com/guyuuan/ACL4SSR/tree/master/Clash/config) 同名，后缀换为 `.yaml`。在本目录查看全部版本。模板不含真实节点，也不设置客户端端口、DNS、TUN 或管理接口。

## 使用方法

以下地址在文件合入 `rm` 分支后生效。以 All In One 为例，复制这行地址即可。

```text
https://raw.githubusercontent.com/guyuuan/ACL4SSR/rm/Sub-Store/ACL4SSR_Online_All_In_One.yaml
```

其他常用模板可右键复制链接地址。

| 模板 | 用途 |
| --- | --- |
| [Online](https://raw.githubusercontent.com/guyuuan/ACL4SSR/rm/Sub-Store/ACL4SSR_Online.yaml) | 标准分流 |
| [Online Full](https://raw.githubusercontent.com/guyuuan/ACL4SSR/rm/Sub-Store/ACL4SSR_Online_Full.yaml) | 地区和应用分组 |
| [Online Mini](https://raw.githubusercontent.com/guyuuan/ACL4SSR/rm/Sub-Store/ACL4SSR_Online_Mini.yaml) | 精简分流 |
| [Online NoAuto](https://raw.githubusercontent.com/guyuuan/ACL4SSR/rm/Sub-Store/ACL4SSR_Online_NoAuto.yaml) | 标准版，手动选择 |
| [Online Full NoAuto](https://raw.githubusercontent.com/guyuuan/ACL4SSR/rm/Sub-Store/ACL4SSR_Online_Full_NoAuto.yaml) | 完整版，手动选择 |

1. 在 Sub-Store 添加机场或本地订阅。多个来源先创建组合订阅，按需去重和重命名，确保节点名称唯一并保留地区信息。
2. 在文件管理中新建 **Mihomo 配置**，来源选择远程，填入上面的模板地址。
3. 添加 **从订阅添加节点** 操作，选中单条订阅或组合订阅。保存后预览，确认顶层 `proxies` 已有节点。
4. 复制 Sub-Store 生成的文件下载地址，导入 Clash Verge Rev 或使用 Mihomo 的 OpenClash。原始模板的节点列表为空，不要直接导入客户端。生成的订阅地址包含私人信息，请勿公开。
5. 模板变化后刷新 Sub-Store 远程文件缓存，再更新客户端订阅。规则表由 Mihomo 每 86400 秒单独更新。使用 GEOIP 的模板需要客户端可用的 GeoIP 数据库。

## 转换行为

- 保持每个 INI 的策略组顺序、首选项、规则优先级和测速地址。精简版只生成原有组。地区组增加国旗与大小写匹配，按节点名称筛选。仅动态成员的组为空时使用 `empty-fallback: REJECT`，选择该组会拒绝连接。原来显式配置的 DIRECT 选项仍然保留。请使用支持该字段的内核，已测试 Mihomo v1.19.36。
- 节点由 Sub-Store 解析和注入。VLESS Reality / Vision、Hysteria2 和 TUIC 等协议的支持取决于 Sub-Store 与客户端版本。模板不会重新编码节点。缺少节点时先对照订阅预览与生成文件的 `proxies`。
- `url-test` 保留测速容差。Mihomo 的 `fallback` 和 `load-balance` 不使用容差，仅保留测试地址和周期。`FINAL` 转为 `MATCH`。
- 现有规则文件带有 DOMAIN、IP-CIDR 等类型前缀，统一采用 classical / text。优先引用本 Fork 的 master。Mihomo 无法按完整 URL 执行 URL-REGEX，生成器会逐行警告，在 rm 的 `Sub-Store/rules/` 生成兼容副本。当前 ChinaMedia 和 ProxyMedia 各跳过 1 条，Download 跳过 7 条。相关流量继续匹配其余规则。
- 若在其他分支或 Fork 发布，请同步修改生成器的 RAW 地址和兼容副本分支、工作流目标分支及文档链接。

## 重新生成

从 rm 分支仓库根目录运行，Python 3.12 和 PyYAML 即可。以下操作只将 master 的 Clash 目录解压到临时目录。

```bash
python3 -m pip install -r scripts/requirements.txt
src=$(mktemp -d)
git fetch origin master
git archive FETCH_HEAD Clash | tar -x -C "$src"
python3 scripts/generate_mihomo.py "$src/Clash"
python3 scripts/validate_mihomo.py "$src/Clash"
# 安装 Mihomo 后，可额外测试空节点和注入测试节点两种情况
python3 scripts/validate_mihomo.py "$src/Clash" --mihomo mihomo --mmdb /path/to/Country.mmdb
```

`Generate Mihomo templates` 工作流每天 UTC 00:45、修改生成脚本或手动触发时运行。校验通过后，若有变化则提交到 rm，需要 GitHub Actions 对此分支具有写权限。若上游删除或改名 INI，校验会报告文件集合不一致，请审核后删除对应旧模板。不要直接编辑生成的 YAML 或规则副本。
