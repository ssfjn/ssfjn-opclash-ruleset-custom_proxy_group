"""Build the public Shadowrocket profile without reading any airport subscription."""
from concurrent.futures import ThreadPoolExecutor
from ipaddress import ip_network
import re
import yaml
from automation.scripts import generate_yaml as core

CONF = "multi-platform-yaml-automation/Shadowrocket.conf"
FOLDER = "generated/shadowrocket/"
PACKAGES = {"com.spotify.music", "com.viu.pad", "com.viu.phone",
            "com.vuclip.viu", "com.zhiliaoapp.musically"}
TYPES = {"DOMAIN", "DOMAIN-SUFFIX", "DOMAIN-KEYWORD", "USER-AGENT", "URL-REGEX",
         "IP-CIDR", "IP-CIDR6", "IP-ASN"}


def convert(data):
    lines = []
    changed = False
    for line in data.decode("utf-8-sig").splitlines():
        row = line.strip()
        if not row or row.startswith(("#", ";", "//")):
            continue
        kind, _, value = row.partition(",")
        if kind == "PROCESS-NAME" and value in PACKAGES:
            lines.append("# Android only: " + row)
            changed = True
            continue
        if kind not in TYPES or not value or not value.strip():
            raise ValueError("Unsupported or empty list rule: " + kind[:30])
        if kind.startswith("IP-"):
            arg, _, flag = value.partition(",")
            if flag not in ("", "no-resolve"):
                raise ValueError("Bad IP rule option")
            if kind == "IP-ASN":
                int(arg)
            else:
                ip_network(arg, strict=False)
            if kind == "IP-CIDR6":
                row = "IP-CIDR," + value
                changed = True
        elif kind == "URL-REGEX":
            re.compile(value)
        elif "," in value:
            raise ValueError("Unexpected rule policy")
        lines.append(row)
    if not any(not s.startswith("#") for s in lines):
        raise ValueError("No usable rules")
    return lines, changed


def group_line(g):
    name = g["name"]
    opts = list(g.get("proxies", []))
    if any(re.search(r"[=\[\]#;\r\n]", item) for item in [name, *opts]):
        raise ValueError("Invalid group name")
    if g["type"] == "select":
        if name in {"Ⓜ️ 微软服务", "🍎 苹果服务"} and "DIRECT" not in opts:
            opts.append("DIRECT")
        opts.append("select=0")
    else:
        for k in ("url", "interval", "timeout", "tolerance"):
            if k in g:
                opts.append(f"{k}={g[k]}")
    if g.get("use"):
        pattern = g.get("filter", ".*")
        if "exclude-filter" in g:
            pattern = "^(?!.*" + g["exclude-filter"] + ").*" + pattern + ".*$"
        if name == "♻️ 自动选择" and g["type"] == "url-test":
            # Match HK / hk and mixed-case multiplier and exclusion labels.
            pattern = "(?i)" + pattern
        if "," in pattern or "\n" in pattern:
            raise ValueError("Unsupported filter delimiter")
        re.compile(pattern)
        opts.append("policy-regex-filter=" + pattern)
    return name + " = " + ",".join([g["type"], *opts])


def build(ini=core.INI, read=core.source_bytes):
    base = yaml.safe_load((core.ROOT / "automation/templates/base.yaml").read_bytes())
    known = {g["name"]: g for g in base["proxy-groups"]}
    providers = base["proxy-providers"]
    group_rows, rule_rows = core.read_ini(ini)
    groups = [core.parse_group(row, known, providers) for _, row in group_rows]
    valid = core.validate_groups(groups, providers, base)
    allowed = {g["name"] for g in groups} | {"DIRECT", "REJECT"}
    if any(set(g.get("proxies", [])) - allowed for g in groups):
        raise ValueError("Unsupported outbound")
    output = ["# SSFJN | Shadowrocket", "[General]", "update-url = " + core.LOCAL + CONF,
              "", "[Proxy Group]", *map(group_line, groups), "", "[Rule]"]
    rules, urls, files = [], [], {}
    for n, row in rule_rows:
        target, source = row.split(",", 1)
        if target not in valid & allowed:
            raise ValueError(f"Unknown policy at line {n}")
        if source in ("[]FINAL", "[]MATCH"):
            rules.append("FINAL," + target)
        elif re.fullmatch(r"\[\]GEOIP,[A-Z]{2}", source):
            rules.append(source[2:] + "," + target)
        else:
            url = core.compatible_source(core.public_source(source))
            urls.append(url)
            rules.append((url, target))
    if not rules or not str(rules[-1]).startswith("FINAL,") or any(
            str(x).startswith("FINAL,") for x in rules[:-1]):
        raise ValueError("Expected exactly one trailing FINAL")
    with ThreadPoolExecutor(max_workers=6) as pool:
        contents = dict(zip(urls, pool.map(read, urls)))
    for rule in rules:
        if isinstance(rule, str):
            output.append(rule)
            continue
        url, target = rule
        rows, changed = convert(contents[url])
        if changed or url.startswith(core.LOCAL):
            path = FOLDER + core.sha256(url.encode()).hexdigest()[:16] + ".list"
            files[path] = "# Source: " + url + "\n" + "\n".join(rows) + "\n"
            url = core.LOCAL + path
        output.append(f"RULE-SET,{url},{target}")
    files[CONF] = "\n".join(output) + "\n"
    return files


if __name__ == "__main__":
    for filename, content in build().items():
        path = core.ROOT / filename
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf8", newline="\n")
        print(filename, len(content.splitlines()))
