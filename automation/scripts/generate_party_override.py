"""Generate a Clash Party YAML override for subscriptions with inline nodes."""
from copy import deepcopy
from pathlib import Path
import yaml

from automation.scripts.generate_clients import DESKTOP
from automation.scripts.generate_yaml import ROOT, ConfigError, reject_private_fields, write_yaml

OUTPUT = "ClashParty-Override.yaml"


def build_override(profile):
    reject_private_fields(profile)
    groups = deepcopy(profile["proxy-groups"])
    for group in groups:
        if "use" in group:
            if group.pop("use") != ["Airport"]:
                raise ConfigError("Only Airport-backed groups can be converted")
            group["include-all-proxies"] = True
    # Clash Party replaces arrays, but merges maps unless the key ends in '!'.
    return {"proxy-groups": groups,
            "rule-providers!": deepcopy(profile["rule-providers"]),
            "rules": list(profile["rules"])}


def example_config(override):
    nodes = [{"name": name, "type": "http", "server": "127.0.0.1", "port": 9}
             for name in ("HK 1x", "HK IEPL", "Singapore", "Japan", "Taiwan", "emby")]
    return {"proxies": nodes, "proxy-groups": override["proxy-groups"],
            "rule-providers": override["rule-providers!"], "rules": override["rules"]}


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = build_override(yaml.safe_load((ROOT / "multi-platform-yaml-automation" / DESKTOP).read_bytes()))
    args.out.mkdir(parents=True, exist_ok=True)
    write_yaml(result, args.out / OUTPUT)
    write_yaml(example_config(result), args.out / "override-test.yaml")
