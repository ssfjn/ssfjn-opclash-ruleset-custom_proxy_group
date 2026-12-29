"""Check public release assets and fingerprint their effective local rules."""
from hashlib import sha256
from pathlib import Path
import yaml
from automation.scripts.generate_yaml import ROOT, PLACEHOLDER, reject_private_fields

DIRECTORY = Path("multi-platform-yaml-automation")
ASSETS = ("OpenClash-Custom.yaml", "ClashMeta-Custom.yaml")


def fingerprint(root):
    digest = sha256()
    for name in ASSETS:
        data = (root / DIRECTORY / name).read_bytes()
        config = yaml.safe_load(data)
        reject_private_fields(config)
        providers = config["proxy-providers"]
        if (set(providers) != {"Airport"} or providers["Airport"]["url"] != PLACEHOLDER
                or data.count(PLACEHOLDER.encode()) != 1 or "proxies" in config):
            raise ValueError("Expected one public Airport placeholder and no inline nodes")
        for key in ("proxy-groups", "rules", "rule-providers"):
            if not config.get(key):
                raise ValueError("Missing " + key)
        digest.update(sha256(data).digest())
    for path in sorted((root / "generated").glob("*.list")):
        if len(path.stem) == 24 and all(c in "0123456789abcdef" for c in path.stem):
            continue  # OpenClash already references content hashes in the YAML.
        digest.update(path.name.encode() + sha256(path.read_bytes()).digest())
    return digest.hexdigest()


if __name__ == "__main__":
    print(fingerprint(ROOT))
