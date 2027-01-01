"""Prepare stable release assets and compare their ordered configuration."""
import argparse
import json
import re
from hashlib import sha256
from pathlib import Path
import yaml
from automation.scripts.generate_yaml import ROOT, LOCAL, PLACEHOLDER, reject_private_fields
from automation.scripts.generate_clients import FILES, active

DIRECTORY = Path("multi-platform-yaml-automation")
ASSETS = ("OpenClash-Custom.yaml", "ClashMeta-Custom.yaml")


def fingerprint(directory, output=None):
    documents = {}
    for name in ASSETS:
        data = (directory / name).read_bytes()
        config = yaml.safe_load(data)
        reject_private_fields(config)
        providers = config["proxy-providers"]
        if (set(providers) != {"Airport"} or providers["Airport"]["url"] != PLACEHOLDER
                or data.count(PLACEHOLDER.encode()) != 1 or "proxies" in config):
            raise ValueError("Expected one public Airport placeholder and no inline nodes")
        for key in ("proxy-groups", "rules", "rule-providers"):
            if not config.get(key):
                raise ValueError("Missing " + key)
        for key, provider in config["rule-providers"].items():
            url = provider.get("url", "")
            prefix = LOCAL + "generated/"
            if not url.startswith(prefix) or not re.fullmatch(r"[a-f0-9]{24}\.list", url[len(prefix):]):
                continue
            # Older OpenClash releases used content-addressed snapshots.
            fixed = FILES[key] + ".list"
            if output is not None:
                folder = directory.parent / "generated"
                snapshot = active((folder / url[len(prefix):]).read_bytes())
                if not snapshot or snapshot != active((folder / fixed).read_bytes()):
                    raise ValueError("Stale fixed list: " + key)
            provider["url"] = prefix + fixed
        documents[name] = config
        if output is not None:
            output.mkdir(parents=True, exist_ok=True)
            (output / name).write_text(
                yaml.safe_dump(config, sort_keys=False, allow_unicode=True, width=4096),
                encoding="utf-8")
    # Ignore formatting and map insertion order, preserve every ordered array.
    return sha256(json.dumps(documents, sort_keys=True).encode()).hexdigest()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--previous", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    current = fingerprint(ROOT / DIRECTORY, args.output)
    if args.previous is None or current != fingerprint(args.previous):
        print(current)
