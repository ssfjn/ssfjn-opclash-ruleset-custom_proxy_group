"""Build Android and desktop profiles independently of OpenClash publication."""
import argparse
from copy import deepcopy
from pathlib import Path
from urllib.parse import unquote
import yaml

from automation.scripts import generate_yaml as core

# A nonempty classical list whose regex cannot match any string, even "".
EMPTY = "DOMAIN-REGEX,^a^"
FILES = {"custom-cn": "custom-cn", "custom-overseas": "custom-overseas",
         "taiwan": "taiwan", "meta": "metaquest", "non-hk": "non-hk", "emby": "emby"}
ANDROID = "ClashMeta-Custom.yaml"
DESKTOP = "ClashParty-Custom.yaml"


def active(data):
    return [s.strip() for s in data.decode("utf-8-sig").splitlines()
            if s.strip() and not s.lstrip().startswith(("#", ";", "//"))]


def build(read=core.source_bytes, ini=core.INI):
    base = yaml.safe_load((core.ROOT / "automation/templates/base.yaml").read_bytes())
    known = {core.public_source(v["url"]): k for k, v in base["rule-providers"].items() if k in FILES}
    fixed, snapshots = {}, {}

    def fetch(url):
        data = read(url)
        if url not in known:
            return data
        key = known[url]
        filename = unquote(url.removeprefix(core.LOCAL))
        rows = active(data)
        exception = core.UA[filename]
        if exception in rows:
            rows.remove(exception)
        if not rows:
            if key != "taiwan":
                raise core.ConfigError("Empty custom list: " + key)
            rows = [EMPTY]
        cleaned = ("\n".join(rows) + "\n").encode()
        if core.rule_format(cleaned, url) != ("classical", "text"):
            raise core.ConfigError("Expected classical text: " + key)
        fixed[key] = cleaned
        return cleaned

    result = core.generate(base, ini, fetch, snapshots=snapshots)
    result["allow-lan"] = False
    result["proxy-providers"]["Airport"]["path"] = "./proxy_provider/ssfjn-airport.yaml"
    probe = deepcopy(result)
    for name, source in result["rule-providers"].items():
        data = snapshots[source["url"]]
        if name in fixed:
            file = FILES[name] + ".list"
            source.update(url=core.LOCAL + "generated/" + file,
                          path="./rule_provider/ssfjn-" + file)
        if source["format"] != "mrs":
            rows = active(data) if source["format"] == "text" else yaml.safe_load(data)["payload"]
            probe["rule-providers"][name] = dict(type="inline", behavior=source["behavior"], payload=rows)
    android = deepcopy(result)
    android.pop("mixed-port")  # let Android manage local ports
    return {ANDROID: android, DESKTOP: result}, fixed, probe


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    profiles, fixed, probe = build()
    directory = args.out / "generated"
    directory.mkdir(parents=True, exist_ok=True)
    for key, content in fixed.items():
        (directory / (FILES[key] + ".list")).write_bytes(content)
    for filename, profile in profiles.items():
        core.write_yaml(profile, args.out / filename)
    core.write_yaml(probe, args.out / "probe.yaml")


if __name__ == "__main__":
    main()
