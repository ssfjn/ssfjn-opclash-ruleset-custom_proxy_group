"""Offline scanner. Default to exact Git index blobs, never print matched values."""
import argparse
import base64
import hashlib
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit, unquote

RULES = {
    "node URI": r"(?:vmess|vless|trojan|ssr?|hysteria2?|hy2|tuic|wireguard|anytls|socks5?)://[^\s]{4,}",
    "credential": r"""(?:^|[,{\s])["']?(?:password|passwd|uuid|private-key|secret|authorization|authentication|api[-_]?key|access[-_]?token|token)["']?\s*[:=]\s*["']?[^\s"'\x60,}]+""",
    "private key": r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
    "access key": r"\b(?:gh[pousr]_[\w]{30,}|github_pat_[\w]{40,}|AKIA[A-Z0-9]{16}|xox[baprs]-[\w-]{12,})",
    "node identifier": r"\b[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\b",
    "subscription URL": r"(?:/link2?/|/sub(?:scribe)?/|/api/v\d+/client/subscribe|[?&](?:token|key|auth|uuid|access_token|password)=)[^\s]{3,}",
    "URL credentials": r"https?://[^/\s]+@",
}
PATTERNS = {k: re.compile(v, re.I) for k, v in RULES.items()}
URL = re.compile(r"""https?://[^\s"'<>\x60,\\]+""", re.I)
ALLOWED = {"github.com", "raw.githubusercontent.com", "www.gstatic.com", "subscription.invalid"}
PRIVATE = re.compile(r"(^|/)(?:private/|secrets/|\.env|SSFJN-CMFA[^/]*\.ya?ml$)|\.(?:local|private|backup)\.ya?ml$|\.(?:bak|pem|p12|key)$", re.I)


def inspect(name, data):
    if PRIVATE.search(name):
        yield 0, "private filename"
    if b"\x00" in data:
        yield 0, "binary file requires review"
        return
    text = data.decode("utf-8-sig")
    config = Path(name).suffix.lower() in {".yaml", ".yml", ".conf", ".ini", ".list", ".json"}
    page = name.endswith(".html") and "_site/" in name
    if page and ("connect-src 'none'" not in text or text.count("https://subscription.invalid/replace-locally") != 2):
        yield 0, "page guard"
    if config and re.search(r"""(?im)^\s*\[Proxy\]\s*$|(?:^|[{,]|^\s*-)\s*["']?(?:server|external-controller)["']?\s*:""", text):
        yield 0, "node or controller"
    for number, line in enumerate(text.splitlines(), 1):
        value = unquote(line.replace(r"\/", "/"))
        if re.search(r"(?i)https?://[^/\s]+/[^\s]*[a-zA-Z0-9_-]{28,}", value):
            for candidate in URL.findall(value):
                if urlsplit(candidate).hostname not in ALLOWED | {"ssfjn.github.io"}:
                    yield number, "unrecognized opaque URL"
        if name == "automation/tests/test_generate_yaml.py":
            value = value.replace("?token=" + "secret" + chr(34), "")
        if name == "automation/web/test.cjs":
            value = value.replace("?key=" + "$&+&test=", "")
        for kind, pattern in PATTERNS.items():
            if pattern.search(value):
                yield number, kind
        if config or page:
            for url in URL.findall(line):
                if url == "https://…":
                    continue
                parsed = urlsplit(url)
                if (parsed.netloc not in ALLOWED or parsed.query or parsed.fragment
                        or (parsed.hostname == "subscription.invalid" and
                            url != "https://subscription.invalid/replace-locally")):
                    yield number, "non-public config URL"
        for blob in re.findall(r"[a-zA-Z0-9+/_-]{60,}={0,2}", line):
            try:
                decoded = base64.urlsafe_b64decode(blob + "==").decode("utf8")
            except ValueError:
                continue
            if any(p.search(decoded) for p in PATTERNS.values()):
                yield number, "encoded credentials"


def index_files():
    raw = subprocess.check_output(["git", "ls-files", "--stage", "-z"])
    with subprocess.Popen(["git", "cat-file", "--batch"], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE) as proc:
        for entry in raw.split(b"\0")[:-1]:
            meta, path = entry.split(b"\t", 1)
            mode, oid, stage = meta.split()
            if mode not in (b"100644", b"100755") or stage != b"0":
                raise ValueError("non-regular index entry")
            proc.stdin.write(oid + b"\n")
            proc.stdin.flush()
            size = int(proc.stdout.readline().split()[2])
            data = proc.stdout.read(size)
            if proc.stdout.read(1) != b"\n":
                raise ValueError("bad object")
            yield path.decode(), data
        proc.stdin.close()


def artifacts(paths):
    for path in paths:
        if path.is_symlink() or not path.is_file():
            raise ValueError("unsafe file")
        yield path.as_posix(), path.read_bytes()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("files", nargs="*", type=Path)
    parser.add_argument("--pages", action="store_true")
    args = parser.parse_args()
    if args.pages:
        args.files = list(Path("_site").iterdir())
        if {p.name for p in args.files} != {"index.html", "CMFA-Offline.html"}:
            raise ValueError("unexpected Pages content")
    issues = count = 0
    for name, data in artifacts(args.files) if args.files else index_files():
        count += 1
        for line, kind in inspect(name, data):
            issues += 1
            label = name if re.fullmatch(r"[\w./-]{1,100}", name) and not re.search(
                r"[a-zA-Z0-9_-]{32,}", name) else hashlib.sha256(name.encode()).hexdigest()[:10]
            print(f"BLOCK {label}:{line} {kind}", file=sys.stderr)
    print(f"Privacy scan: {count} files, {issues} findings")
    return int(bool(issues) or not count)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        sys.exit("Privacy scan failed safely. Check file type, encoding and index.")
