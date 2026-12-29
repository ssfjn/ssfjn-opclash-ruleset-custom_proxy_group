"""Generate the public OpenClash configuration from the repository INI."""
import argparse
from copy import deepcopy
from hashlib import sha256
from io import BytesIO
import ipaddress
from pathlib import Path
import re
import sys
from tempfile import NamedTemporaryFile
from urllib.parse import quote, unquote, urlsplit
from urllib.request import HTTPRedirectHandler, build_opener

import yaml
import zstandard

ROOT = Path(__file__).resolve().parents[2]
INI = ROOT / "ssfjn-opclash-ruleset-custom_proxy_group.ini"
PLACEHOLDER = "https://subscription.invalid/replace-locally"
REPOSITORY = "ssfjn/ssfjn-opclash-ruleset-custom_proxy_group"
BUILTINS = {"DIRECT", "REJECT", "REJECT-DROP", "PASS", "COMPATIBLE"}
CLASSICAL = set("""
DOMAIN DOMAIN-SUFFIX DOMAIN-KEYWORD DOMAIN-REGEX DOMAIN-WILDCARD GEOSITE
GEOIP SRC-GEOIP IP-ASN SRC-IP-ASN IP-CIDR IP-CIDR6 SRC-IP-CIDR IP-SUFFIX
SRC-IP-SUFFIX SRC-PORT DST-PORT IN-PORT DSCP PROCESS-NAME PROCESS-PATH
PROCESS-NAME-REGEX PROCESS-PATH-REGEX PROCESS-NAME-WILDCARD
PROCESS-PATH-WILDCARD NETWORK UID IN-TYPE IN-USER IN-NAME
""".split())
RULE_OPTIONS = {
    "IP-ASN", "GEOIP", "IP-CIDR", "IP-CIDR6", "IP-SUFFIX",
}
UPSTREAM = "https://raw.githubusercontent.com/blackmatrix7/ios_rule_script/"
PROVIDER_LIMIT = 8 * 1024 * 1024


class ConfigError(ValueError):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def public_source(value):
    try:
        url = urlsplit(value)
    except ValueError:
        raise ConfigError("规则源 URL 无效") from None
    if (url.scheme != "https" or url.query or url.fragment
            or url.netloc not in {"github.com", "raw.githubusercontent.com"}):
        raise ConfigError("规则源必须是无凭据、查询参数或片段的公开 GitHub HTTPS 链接")
    fields = url.path.lstrip("/").split("/")
    if url.netloc == "github.com":
        if len(fields) < 5 or fields[2] not in {"blob", "raw"}:
            raise ConfigError("无法识别 GitHub 文件链接")
        del fields[2]
    if fields[2:4] in (["refs", "heads"], ["refs", "tags"]):
        # Keep tag refs explicit. Head refs can use GitHub's short Raw path.
        if fields[3] == "heads":
            del fields[2:4]
    fields = [unquote(field) for field in fields]
    if len(fields) < 4 or any(
        not field or field in {".", ".."} or re.search(r"[/\\\x00-\x1f]", field)
        for field in fields
    ):
        raise ConfigError("无效或含歧义的 GitHub 文件路径")
    return "https://raw.githubusercontent.com/" + "/".join(
        quote(field, safe="-._~") for field in fields
    )


def compatible_source(url):
    # These two exact substitutions are present in the working baseline.
    for name in ("Spotify", "OpenAI"):
        if url == f"{UPSTREAM}master/rule/Loon/{name}/{name}.list":
            return f"{UPSTREAM}master/rule/Clash/{name}/{name}.list"
    return url


def source_bytes(url):
    fields = unquote(urlsplit(url).path).lstrip("/").split("/")
    if "/".join(fields[:3]) == f"{REPOSITORY}/main":
        local = ROOT.joinpath(*fields[3:]).resolve()
        if not local.is_relative_to(ROOT) or not local.is_file():
            raise ConfigError("当前 checkout 中找不到仓库内的规则文件")
        if local.stat().st_size > PROVIDER_LIMIT:
            raise ConfigError("规则文件超过大小限制")
        return local.read_bytes()
    try:
        with build_opener(NoRedirect).open(url, timeout=25) as response:
            data = response.read(PROVIDER_LIMIT + 1)
    except OSError:
        raise ConfigError("无法读取远程公开规则源") from None
    if len(data) > PROVIDER_LIMIT:
        raise ConfigError("规则文件超过大小限制")
    return data


def check_classical(entry, inline=False):
    kind, *args = entry.split(",")
    if inline and kind in {"MATCH", "FINAL"} and not args:
        return "MATCH", []
    if kind not in CLASSICAL:
        label = kind if re.fullmatch(r"[A-Z][A-Z0-9-]{0,40}", kind) else "未知"
        raise ConfigError(f"不支持的规则类型 {label}")
    if not args or not args[0].strip():
        raise ConfigError(f"{kind} 缺少匹配值")
    if len(args) > 1 and (kind not in RULE_OPTIONS or args[1:] != ["no-resolve"]):
        raise ConfigError(f"{kind} 含不支持的参数")
    return kind, args


def rule_format(data, url):
    if data.startswith(b"\x28\xb5\x2f\xfd") or url.lower().endswith(".mrs"):
        try:
            decoder = zstandard.ZstdDecompressor(max_window_size=8192)
            with decoder.stream_reader(BytesIO(data)) as stream:
                header = stream.read(13)
        except zstandard.ZstdError:
            raise ConfigError("无法解压 MRS 文件头") from None
        if len(header) != 13 or header[:4] != b"MRS\x01" or header[4] not in (0, 1):
            raise ConfigError("无法识别 MRS 文件头或 behavior")
        if int.from_bytes(header[5:13], byteorder="big", signed=True) <= 0:
            raise ConfigError("MRS 规则源为空或条目数无效")
        return ("domain", "ipcidr")[header[4]], "mrs"
    try:
        rows = [
            (number, row.strip())
            for number, row in enumerate(data.decode("utf-8-sig").splitlines(), 1)
            if row.strip() and not row.lstrip().startswith(("#", ";", "//"))
        ]
    except UnicodeDecodeError:
        raise ConfigError("远程规则必须使用 UTF-8 或受支持的 MRS 格式") from None
    fmt = "text"
    if rows and (rows[0][1].startswith("payload:") or url.lower().endswith((".yaml", ".yml"))):
        fmt = "yaml"
        try:
            document = yaml.safe_load(data)
        except yaml.YAMLError:
            raise ConfigError("规则源 YAML 无效") from None
        if not isinstance(document, dict) or set(document) != {"payload"}:
            raise ConfigError("规则源 YAML 须只有 payload 字段")
        payload = document["payload"]
        if not isinstance(payload, list) or not all(isinstance(row, str) for row in payload):
            raise ConfigError("规则源 payload 须为字符串列表")
        rows = list(enumerate(payload, 1))
    if not rows:
        raise ConfigError("规则源为空")
    behaviors = set()
    for number, entry in rows:
        try:
            if "," in entry:
                check_classical(entry)
                behaviors.add("classical")
            else:
                try:
                    ipaddress.ip_network(entry, strict=False)
                except ValueError:
                    if not re.fullmatch(r"(?:\+\.|\*\.|\.)?[\w-]+(?:\.[\w*-]+)*", entry):
                        raise ConfigError("不支持的域名或 IP 条目")
                    behaviors.add("domain")
                else:
                    behaviors.add("ipcidr")
        except ConfigError as error:
            unit = "payload 条目" if fmt == "yaml" else "源文件行"
            raise ConfigError(f"{unit} {number} {error}") from None
    if len(behaviors) != 1:
        raise ConfigError("规则源混用了不同的 behavior")
    return behaviors.pop(), fmt


def read_ini(path):
    groups, rules, flags = [], [], set()
    section = False
    for number, raw in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith(("#", ";")):
            continue
        if line == "[custom]" and not section:
            section = True
            continue
        key, separator, value = line.partition("=")
        key, value = key.strip(), value.strip()
        if section and separator and value:
            if key == "custom_proxy_group":
                groups.append((number, value))
                continue
            if key == "ruleset":
                rules.append((number, value))
                continue
            if key in {"enable_rule_generator", "overwrite_original_rules"}:
                if key not in flags and value == "true":
                    flags.add(key)
                    continue
        raise ConfigError(f"INI 第 {number} 行含无效或不支持的指令")
    if not groups or not rules:
        raise ConfigError("INI 必须包含策略组和规则")
    return groups, rules


def native_filter(pattern):
    # The deployed baseline treats the dots in these specific alternatives literally.
    if pattern == "(emby|🇭🇰 福利|0.1x)":
        pattern = r"(emby|🇭🇰 福利|0\.1x)"
    lookahead = re.fullmatch(
        r"\(\?=\.\*\(([\w |.🇭🇰-]+)\)\)\^\(\(\?!\(([\w |.🇭🇰-]+)\)\)\.\)\*\$",
        pattern,
    )
    if lookahead:
        include, exclude = lookahead.groups()
        if exclude == "IEPL|2.0|2倍|2x|3.0|3倍|3x|4.0|4倍|4x|5.0|5倍|5x|emby":
            exclude = exclude.replace(".", r"\.")
        return {"filter": f"({include})", "exclude-filter": f"({exclude})"}
    if pattern == ".*":
        return {}
    # Restrict legacy expressions to the portable subset. The kernel checks
    # the final compiled filters as part of configuration validation.
    if re.search(r"\(\?(?![:imsU-])|\\[1-9]|(?:[+*?]|\{\d+,?\d*\})\+", pattern):
        raise ConfigError("筛选含无法安全转换的正则语法")
    return {"filter": pattern}


def parse_group(value, base_groups, providers):
    name, kind, *fields = value.split("\x60")
    if not name.strip() or "," in name or kind not in {"select", "url-test"}:
        raise ConfigError("无效策略组或不支持的策略组类型")
    group = deepcopy(base_groups.get(name, {}))
    base_use = group.get("use") or list(providers)
    for key in (
        "proxies", "use", "filter", "exclude-filter", "url", "interval",
        "timeout", "tolerance", "include-all", "include-all-proxies",
        "include-all-providers",
    ):
        group.pop(key, None)
    group.update(name=name, type=kind)
    if kind == "url-test":
        if fields and fields[0] == "select":
            fields.pop(0)
        if len(fields) < 3:
            raise ConfigError("url-test 缺少节点来源、测速地址或参数")
        url, timing = fields[-2:]
        fields = fields[:-2]
        allowed_urls = {
            item.get("url") for item in base_groups.values() if item.get("type") == "url-test"
        }
        if url == "http://www.gstatic.com/generate_204":
            url = "https://www.gstatic.com/generate_204"
        if url not in allowed_urls:
            raise ConfigError("测速地址须为模板中声明的公开测速地址")
        if not re.fullmatch(r"[1-9]\d*(?:,\d*(?:,\d*)?)?", timing):
            raise ConfigError("测速参数须为 interval[,timeout[,tolerance]]")
        interval, timeout, tolerance = (timing.split(",") + ["", ""])[:3]
        group.update(url=url, interval=int(interval), tolerance=int(tolerance or "50"))
        if timeout:
            group["timeout"] = int(timeout)
    proxies, selector = [], None
    exclude = None
    for field in fields:
        if field.startswith("exclude-filter=") and field[15:] and exclude is None:
            exclude = field[15:]
        elif field.startswith("[]") and field[2:] and selector is None and exclude is None:
            proxies.append(field[2:])
        elif field and not field.startswith(("[]", "exclude-filter=")) and selector is None and exclude is None:
            selector = field.removeprefix("filter=")
            if not selector:
                raise ConfigError("filter 不能为空")
        else:
            raise ConfigError("节点筛选须为单一且位于静态选项之后的表达式")
    if proxies:
        group["proxies"] = proxies
    if selector or exclude:
        if not base_use:
            raise ConfigError("有节点筛选但模板未声明 proxy-providers")
        group["use"] = base_use
        if selector:
            group.update(native_filter(selector))
        if exclude:
            if "exclude-filter" in group:
                raise ConfigError("不能同时使用负向前瞻和 exclude-filter")
            # .* is meaningful as an exclusion, so keep it explicitly.
            parsed = native_filter(exclude)
            if "exclude-filter" in parsed:
                raise ConfigError("exclude-filter 必须为原生筛选表达式")
            group["exclude-filter"] = parsed.get("filter", exclude)
    if not proxies and not selector and not exclude:
        raise ConfigError("策略组没有节点来源")
    return group


def validate_groups(groups, providers, base):
    names = [group["name"] for group in groups]
    if len(set(names)) != len(names):
        raise ConfigError("策略组名称重复")
    nodes = {entry["name"] for entry in base.get("proxies", [])}
    if set(names) & (BUILTINS | nodes):
        raise ConfigError("策略组与内置出口或静态节点重名")
    outbounds = set(names) | BUILTINS | nodes
    edges = {}
    for group in groups:
        name = group["name"]
        proxies = group.get("proxies", [])
        if set(proxies) - outbounds or set(group.get("use", [])) - set(providers):
            raise ConfigError("策略组含无效引用")
        if "default-selected" in group and group["default-selected"] not in proxies:
            raise ConfigError("策略组的 default-selected 未指向静态选项")
        edges[name] = set(proxies) & set(names)
    done = set()

    def visit(name, active):
        if name in active:
            raise ConfigError("策略组参与循环引用")
        if name not in done:
            for child in edges[name]:
                visit(child, active | {name})
            done.add(name)

    for name in names:
        visit(name, set())
    return outbounds


def reject_private_fields(value):
    if isinstance(value, dict):
        for key, item in value.items():
            if str(key).lower() in {"secret", "token", "password", "authentication",
                                     "header", "headers", "authorization", "uuid", "private-key"}:
                raise ConfigError("模板含敏感字段")
            reject_private_fields(item)
    elif isinstance(value, list):
        for item in value:
            reject_private_fields(item)
    elif isinstance(value, str) and "://" in value and value not in {
        PLACEHOLDER, "https://www.gstatic.com/generate_204"
    }:
        public_source(value)


LOCAL = f"https://raw.githubusercontent.com/{REPOSITORY}/main/"
MEDIA = "https://raw.githubusercontent.com/ACL4SSR/ACL4SSR/master/Clash/ProxyMedia.list"
AMAZON = r"URL-REGEX,^https?:\/\/www\.amazon\.com\/(Amazon-Video|gp\/video)\/"
UA = {name + ".list": "USER-AGENT," + name + "*" for name in (
    "自建国内网址", "台湾节点", "MetaQuest", "非香港节点", "自建国外节点网址"
)}
UA["流媒体自建网址.list"] = "USER-AGENT,流媒体自建网址*"


def prepare_source(url, data, artifacts):
    filename = unquote(url[len(LOCAL):]) if url.startswith(LOCAL) else ""
    if filename not in UA and url != MEDIA:
        return url, data
    original = data.decode("utf-8-sig").splitlines()
    rows = original.copy()
    exception = AMAZON if url == MEDIA else UA[filename]
    for index, row in enumerate(rows):
        if row.strip() == exception:
            # Keep line numbers stable for errors, including duplicate exceptions.
            rows[index] = ""
            print(f"{filename or 'ProxyMedia.list'} 第 {index+1} 行："
                  + ("仅验证时排除已知 Amazon URL-REGEX，保留上游链接" if url == MEDIA
                     else "兼容副本排除已确认 USER-AGENT"), file=sys.stderr)
            break
    else:
        return url, data
    cleaned = ("\n".join(rows) + "\n").encode()
    if url == MEDIA:
        return url, cleaned
    if filename == "台湾节点.list" and not any(
        line.strip() and not line.lstrip().startswith(("#", ";", "//")) for line in rows
    ):
        print("台湾节点.list 无剩余规则，本次不引用，保留策略组", file=sys.stderr)
        return None, None
    path = "generated/" + sha256(cleaned).hexdigest()[:24] + ".list"
    artifacts[path] = cleaned
    return LOCAL + path, cleaned


def generate(base, ini, read_source=source_bytes, *, artifacts=None, snapshots=None):
    artifacts = {} if artifacts is None else artifacts
    snapshots = {} if snapshots is None else snapshots
    providers = base["proxy-providers"]
    for provider in providers.values():
        if (provider.get("type") != "http" or provider.get("url") != PLACEHOLDER
                or "header" in provider):
            raise ConfigError("模板的机场 provider 必须使用公开占位 URL 且不含认证头")
    if not providers or any(p.get("interval") != 3600 for p in providers.values()):
        raise ConfigError("机场更新间隔必须为 3600 秒")
    reject_private_fields(base)
    base_groups = {group["name"]: group for group in base["proxy-groups"]}
    base_rules = {
        public_source(provider["url"]): (name, provider)
        for name, provider in base["rule-providers"].items()
    }
    group_lines, rule_lines = read_ini(ini)
    groups = []
    for number, value in group_lines:
        try:
            groups.append(parse_group(value, base_groups, providers))
        except (ConfigError, ValueError) as error:
            raise ConfigError(f"INI 第 {number} 行 {error}") from None
    outbounds = validate_groups(groups, providers, base)
    converted, sources, errors = [], {}, []
    seen = {}
    for number, value in rule_lines:
        try:
            target, separator, source = value.partition(",")
            if not separator or target not in outbounds:
                raise ConfigError("规则指向未声明的出口")
            if source.startswith("[]"):
                kind, args = check_classical(source[2:], inline=True)
                converted.append(",".join([kind, *args[:1], target, *args[1:]]))
                if kind == "MATCH" and number != rule_lines[-1][0]:
                    raise ConfigError("MATCH/FINAL 必须放在最后")
                continue
            url = compatible_source(public_source(source))
            if url not in seen:
                known = base_rules.get(url)
                provider_name, provider = known or (
                    "rules-" + sha256(url.encode()).hexdigest()[:16], {},
                )
                try:
                    published, data = prepare_source(url, read_source(url), artifacts)
                    if published is None:
                        seen[url] = None
                        continue
                    behavior, fmt = rule_format(data, url)
                    snapshots[published] = data
                except ConfigError as error:
                    seen[url] = None
                    raise ConfigError(f"规则集 {provider_name} {error}") from None
                if provider_name in sources:
                    raise ConfigError("规则集名称冲突")
                sources[provider_name] = {
                    **provider,
                    "type": "http",
                    "behavior": behavior,
                    "format": fmt,
                    "url": published,
                    "interval": 86400,
                    "path": provider.get("path", f"./rule_provider/{provider_name}.{fmt}"),
                }
                seen[url] = provider_name
            if seen[url] is not None:
                converted.append(f"RULE-SET,{seen[url]},{target}")
        except (ConfigError, ValueError) as error:
            errors.append(f"INI 第 {number} 行 {error}")
    if not converted or not converted[-1].startswith("MATCH,"):
        errors.append("最后一条规则必须为 MATCH/FINAL")
    if errors:
        raise ConfigError("\n".join(errors))
    for rule in converted:
        if rule.startswith("RULE-SET,") and rule.split(",")[1] not in sources:
            raise ConfigError("RULE-SET 引用了未声明的 rule-provider")
    result = {**base, "proxy-groups": groups, "rule-providers": sources, "rules": converted}
    reject_private_fields(result)
    return result


def write_yaml(document, output):
    rendered = yaml.safe_dump(document, sort_keys=False, allow_unicode=True, width=4096)
    if yaml.safe_load(rendered) != document:
        raise ConfigError("生成的 YAML 无法无损读取")
    with NamedTemporaryFile(
        mode="w", encoding="utf-8", newline="\n", dir=output.parent, delete=False,
    ) as stream:
        temporary = Path(stream.name)
        stream.write(rendered)
    try:
        temporary.replace(output)
    finally:
        temporary.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ini", type=Path, default=INI)
    parser.add_argument("--template", type=Path, default=ROOT / "automation/templates/base.yaml")
    parser.add_argument("--output", type=Path, default=ROOT / "multi-platform-yaml-automation/OpenClash-Custom.yaml")
    parser.add_argument("--probe", type=Path, help="额外输出仅供内核检查的内联规则配置")
    parser.add_argument("--inline-local", action="store_true",
                        help="本地试用版，将自建兼容副本内嵌，无需先发布到 GitHub")
    args = parser.parse_args()
    try:
        if args.output.resolve() in {args.template.resolve(), args.ini.resolve()}:
            raise ConfigError("输出不得覆盖输入文件")
        base = yaml.safe_load(args.template.read_text(encoding="utf-8-sig"))
        cache, artifacts = {}, {}
        result = generate(base, args.ini, source_bytes, artifacts=artifacts, snapshots=cache)
        if args.probe:
            if args.probe.resolve() in {p.resolve() for p in (args.ini, args.template, args.output)}:
                raise ConfigError("内核检查文件路径冲突")
            probe = deepcopy(result)
            for name, provider in probe["rule-providers"].items():
                data = cache[provider["url"]]
                if provider["format"] == "mrs":
                    continue
                if provider["format"] == "yaml":
                    rows = yaml.safe_load(data)["payload"]
                else:
                    rows = [line.strip() for line in data.decode("utf-8-sig").splitlines()
                            if line.strip() and not line.lstrip().startswith(("#", ";", "//"))]
                probe["rule-providers"][name] = {
                    "type": "inline", "behavior": provider["behavior"], "payload": rows,
                }
            write_yaml(probe, args.probe)
        if args.inline_local:
            for name, provider in result["rule-providers"].items():
                relative = provider["url"].removeprefix(LOCAL)
                if relative in artifacts:
                    rows = [r.strip() for r in artifacts[relative].decode().splitlines()
                            if r.strip() and not r.lstrip().startswith(("#", ";", "//"))]
                    result["rule-providers"][name] = {
                        "type": "inline", "behavior": provider["behavior"], "payload": rows,
                    }
            artifacts.clear()
        for relative, content in artifacts.items():
            destination = args.output.parent / relative
            destination.parent.mkdir(exist_ok=True)
            destination.write_bytes(content)
        write_yaml(result, args.output)
    except ConfigError as error:
        print(error, file=sys.stderr)
        return 1
    except (OSError, KeyError, TypeError, UnicodeError, ValueError, yaml.YAMLError):
        print("无法读取输入或写入输出，请检查文件与模板结构", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
