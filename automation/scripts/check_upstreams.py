"""Independent anomaly alert for public upstream lists. Never download user URLs."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
from urllib.request import HTTPRedirectHandler, build_opener

ROOT = Path(__file__).resolve().parents[2]
BASE = Path(__file__).with_name("rule_counts.json")
PUBLIC = re.compile(r"https://raw\.githubusercontent\.com/(?:ACL4SSR/ACL4SSR/master/Clash/|blackmatrix7/ios_rule_script/master/rule/Clash/)[a-zA-Z0-9_/-]+\.list")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def size(url):
    with build_opener(NoRedirect).open(url, timeout=20) as response:
        raw = response.read(4000001)
    if len(raw) > 4000000:
        raise ValueError()
    rules = [s.strip() for s in raw.decode("utf-8-sig").splitlines()
             if s.strip() and not s.strip().startswith(("#", ";", "//"))]
    if not rules or any(not re.fullmatch(
            r"(?:DOMAIN(?:-SUFFIX|-KEYWORD)?|IP-CIDR6?|IP-ASN|PROCESS-NAME|URL-REGEX),.+", s)
            for s in rules):
        raise ValueError()
    return len(rules)


def check(url):
    try:
        return url, size(url)
    except Exception:
        return url, 0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--record", action="store_true")
    args = parser.parse_args()
    text = (ROOT / "multi-platform-yaml-automation/ClashMeta-Custom.yaml").read_text("utf8")
    urls = sorted(set(re.findall(r"(?m)^\s+url: (https://raw\.githubusercontent\.com/\S+)$", text)))
    urls = [url for url in urls if not url.startswith("https://raw.githubusercontent.com/ssfjn/ssfjn-opclash-ruleset-custom_proxy_group/main/generated/")]
    if not urls or not all(PUBLIC.fullmatch(url) for url in urls):
        raise SystemExit("Unexpected source, review before requesting")
    with ThreadPoolExecutor(5) as pool:
        current = dict(pool.map(check, urls))
    if args.record and all(current.values()):
        BASE.write_text(json.dumps(current, indent=2) + "\n", encoding="utf8")
    baseline = json.loads(BASE.read_text("utf8"))
    bad = False
    for url in sorted(set(current) | set(baseline)):
        old, new = baseline.get(url, 0), current.get(url, 0)
        if not old or not new or abs(old-new) > max(3, old * 0.5):
            print("Review source", urls.index(url) + 1 if url in urls else "removed", old, new)
            bad = True
    print("Public sources checked:", len(current))
    return int(bad)


if __name__ == "__main__":
    raise SystemExit(main())
