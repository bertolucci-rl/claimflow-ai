"""Bounded public-tree scan; reports paths/rule IDs, never matched secret values."""

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path

RULES = {
    "private-key": re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    "credential": re.compile(
        r"(?:sk-[A-Za-z0-9]{20,}|gh[pousr]_[A-Za-z0-9]{30,}|AKIA[A-Z0-9]{16})"
    ),
    "credential-url": re.compile(r"https?://[^\s/@:]+:[^\s/@]+@"),
    "personal-path": re.compile(r"[A-Za-z]:[/\\]Users[/\\][^\s/\\]+", re.I),
    "private-endpoint": re.compile(
        r"https?://(?:localhost|127\.0\.0\.1|10\.\d+\.\d+\.\d+|192\.168\.\d+\.\d+|172\.(?:1[6-9]|2\d|3[01])\.\d+\.\d+)(?=[:/\s]|$)",
        re.I,
    ),
}
FORBIDDEN_SUFFIXES = {
    ".pdf",
    ".docx",
    ".xlsx",
    ".pkl",
    ".pickle",
    ".onnx",
    ".pt",
    ".bin",
    ".pem",
    ".key",
    ".sqlite",
    ".log",
}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path(".local/sanitization-p3.json"))
    parser.add_argument(
        "--private-terms",
        type=Path,
        help="Optional local comparison set outside repository; never copied",
    )
    args = parser.parse_args()
    raw = subprocess.check_output(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"]
    )
    paths = sorted(set(p.decode("utf-8") for p in raw.split(b"\0") if p))
    terms = (
        args.private_terms.read_text(encoding="utf-8").splitlines() if args.private_terms else []
    )
    findings = []
    inventory = []
    hosts = set()
    for name in paths:
        path = Path(name)
        if not path.is_file():
            continue
        data = path.read_bytes()
        inventory.append(
            {"path": name, "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}
        )
        if path.suffix.lower() in FORBIDDEN_SUFFIXES or (
            path.name.startswith(".env") and path.name != ".env.example"
        ):
            findings.append({"path": name, "rule": "forbidden-artifact"})
        try:
            content = data.decode("utf-8")
        except UnicodeDecodeError:
            findings.append({"path": name, "rule": "non-text-artifact"})
            continue
        for rule, pattern in RULES.items():
            if pattern.search(content):
                findings.append({"path": name, "rule": rule})
        if any(t.strip() and t.casefold() in (name + "\n" + content).casefold() for t in terms):
            findings.append({"path": name, "rule": "private-comparison-term"})
        hosts.update(re.findall(r"https?://([A-Za-z0-9.-]+)(?:[/\s)\"]|$)", content))
        if path.suffix == ".json":
            json.loads(content)
    result = {
        "scope": "git tracked and non-ignored untracked files; working tree bytes",
        "private_comparison_executed": bool(args.private_terms),
        "files_scanned": len(inventory),
        "findings": findings,
        "url_hosts": sorted(hosts),
        "files": inventory,
        "limits": [
            "No semantic paraphrase or original-source comparison unless private terms supplied",
            "No Git history scan, runtime privacy test or license clearance",
            "Ignored local model, environment, caches and execution artifacts excluded",
        ],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({k: v for k, v in result.items() if k != "files"}, indent=2))
    if findings:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
