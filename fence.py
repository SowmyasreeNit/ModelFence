"""Offline AI policy checks for project manifests and Ollama settings."""
import argparse
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

SDK = {"openai": "OpenAI", "@anthropic-ai/sdk": "Anthropic",
       "anthropic": "Anthropic", "ollama": "Ollama",
       "@google/genai": "Google GenAI", "google-genai": "Google GenAI",
       "transformers": "Transformers", "groq": "Groq"}
SKIP = {".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build"}


def dependencies(name, data):
    if name == "package.json":
        obj = json.loads(data)
        for key in ("dependencies", "devDependencies", "optionalDependencies"):
            group = obj.get(key, {})
            if not isinstance(group, dict):
                raise ValueError
            yield from group
    else:
        for line in data.splitlines():
            match = re.match(r"\s*([\w.-]+)", line)
            if match:
                yield re.sub(r"[-_.]+", "-", match[1].lower())


def settings(data):
    values = {}
    for line in data.splitlines():
        match = re.fullmatch(r'\s*(?:export\s+)?(OLLAMA_HOST|OLLAMA_ORIGINS)\s*=\s*(.*?)\s*', line)
        if match:
            values[match[1]] = match[2].split(" #", 1)[0].strip().strip("' \"")
    host = values.get("OLLAMA_HOST")
    if host:
        parsed = urlsplit(host if "://" in host else "//" + host)
        if parsed.hostname in ("0.0.0.0", "::", "*") or host.startswith(":"):
            yield "high", "BIND", "Ollama wildcard bind", "Use 127.0.0.1:11434 for local-only serving."
        elif parsed.hostname not in ("localhost", "127.0.0.1", "::1"):
            yield "review", "HOST", "Custom Ollama host", "Verify server vs client use and intended access."
    if "*" in values.get("OLLAMA_ORIGINS", ""):
        yield "review", "CORS", "Wildcard in allowed origins", "List only required browser origins."


def scan(root, approved=()):
    root = Path(root)
    if not root.is_dir():
        raise ValueError
    report = dict(checked=0, inventory=[], findings=[], incomplete=[])
    stack = [root]
    while stack:
        path = stack.pop()
        rel = path.relative_to(root).as_posix()
        try:
            if path.is_symlink():
                continue
            if path.is_dir():
                stack.extend(p for p in sorted(path.iterdir(), reverse=True) if p.name not in SKIP)
                continue
            name = path.name
            if name not in ("requirements.txt", "package.json", ".env") and not name.startswith(".env."):
                continue
            if not path.is_file() or path.stat().st_size > 2_000_000:
                raise ValueError
            data = path.read_text(encoding="utf-8-sig")
            if name.startswith(".env"):
                issues = list(settings(data))
            else:
                issues = []
                for pkg in sorted(set(dependencies(name, data)) & SDK.keys()):
                    allowed = pkg in approved
                    report["inventory"].append(dict(package=pkg, tool=SDK[pkg], file=rel, approved=allowed))
                    if not allowed:
                        issues.append(("review", "SDK", pkg + " outside allowlist",
                                       "Confirm business need before approving this dependency."))
            for level, rule, title, fix in issues:
                report["findings"].append(dict(level=level, rule=rule, title=title, file=rel, fix=fix))
            report["checked"] += 1
        except (OSError, ValueError, AttributeError, RecursionError):
            report["incomplete"].append(rel)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--policy", type=Path, help="Trusted JSON list of permitted package names")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        allowed = json.loads(args.policy.read_text(encoding="utf8")) if args.policy else []
        if not isinstance(allowed, list) or not all(isinstance(x, str) and x in SDK for x in allowed):
            raise ValueError
        report = scan(args.root, allowed)
    except (ValueError, OSError, RecursionError):
        parser.error("Check project directory and policy format.")
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(f"ModelFence | {report['checked']} files | {len(report['findings'])} findings")
        for item in report["inventory"]:
            print(item["package"], "approved" if item["approved"] else "review", ascii(item["file"]))
        for item in report["findings"]:
            print(item["level"].upper(), item["rule"], ascii(item["file"]), item["title"])
            print("  ", item["fix"])
        for path in report["incomplete"]:
            print("INCOMPLETE", ascii(path))
        if not report["checked"]:
            print("No supported files checked.")
    if report["incomplete"] or not report["checked"]:
        return 2
    return int(bool(report["findings"]))


if __name__ == "__main__":
    sys.exit(main())
