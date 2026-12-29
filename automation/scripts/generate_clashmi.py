"""Generate a plain Mihomo mapping for Clash Mi Android and iOS."""
import yaml
from automation.scripts.generate_yaml import ROOT, reject_private_fields, write_yaml
from automation.scripts.generate_party_override import OUTPUT as PARTY

OUTPUT = "ClashMi-Override.yaml"


def convert(data):
    reject_private_fields(data)
    if set(data) != {"proxy-groups", "rule-providers!", "rules"}:
        raise ValueError("Unexpected Party override schema")
    providers = data["rule-providers!"]
    for rule in data["rules"]:
        if rule.startswith("RULE-SET,") and rule.split(",")[1] not in providers:
            raise ValueError("Missing rule provider")
    return {"proxy-groups": data["proxy-groups"], "rule-providers": providers,
            "rules": data["rules"]}


if __name__ == "__main__":
    write_yaml(convert(yaml.safe_load((ROOT / "multi-platform-yaml-automation" / PARTY).read_bytes())), ROOT / "multi-platform-yaml-automation" / OUTPUT)
