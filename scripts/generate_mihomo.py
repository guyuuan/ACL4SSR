"""Generate Sub-Store templates from the fork's Clash tree."""
import argparse
import json
import re
import sys
from functools import lru_cache
from pathlib import Path

import yaml

CDN = "https://cdn.jsdelivr.net/gh/guyuuan/ACL4SSR@"
OUT = Path("Sub-Store")
FLAGS = {"香港": "🇭🇰", "台湾": "🇹🇼|🇨🇳|臺", "日本": "🇯🇵", "美国": "🇺🇸|🇺🇲",
         "韩国": "🇰🇷", "狮城": "🇸🇬", "欧洲": "🇪🇺"}


def group(value):
    name, kind, *items = value.split("`")
    result = {"name": name, "type": kind}
    if kind in ("url-test", "fallback", "load-balance"):
        *items, url, timings = items
        parts = timings.split(",")
        if len(parts) > 3:
            raise ValueError(timings)
        interval, timeout, tolerance = parts + [""] * (3 - len(parts))
        result.update(url=url, interval=int(interval))
        if timeout:
            result["timeout"] = int(timeout) * 1000
        if tolerance and kind == "url-test":
            result["tolerance"] = int(tolerance)
        elif tolerance:
            print(f"Warning: {kind} ignores tolerance {tolerance} for {name}", file=sys.stderr)
    elif kind != "select":
        raise ValueError(kind)
    fixed = [s[2:] for s in items if s.startswith("[]")]
    if fixed:
        result["proxies"] = fixed
    if len(fixed) < len(items):
        if len(fixed) + 1 != len(items) or items[-1].startswith("[]"):
            raise ValueError(f"Unsupported member order: {value}")
        result["include-all-proxies"] = True
        result["empty-fallback"] = "REJECT"
        pattern = items[-1]
        if pattern != ".*":
            for region, flags in FLAGS.items():
                if name.endswith(region + "节点"):
                    # Avoid matching 'us' in 'Russia' or 'Australia'.
                    pattern = re.sub(r'(?<=[(|])(US|HK|hk|KR|JP|SG|TW)(?=[|)])',
                                     r'(?<![A-Za-z])\1(?![A-Za-z])', pattern)
                    pattern = f"(?i){pattern}|{flags}"
            result["filter"] = pattern
    return result


@lru_cache(None)
def provider(root, rel):
    source = root / rel
    lines = source.read_text(encoding="utf-8-sig").splitlines()
    compatible = []
    for n, line in enumerate(lines, 1):
        if line.startswith("URL-REGEX,"):
            print(f"Warning: omitted unsupported URL-REGEX {rel}:{n}", file=sys.stderr)
            continue
        if line.strip() and not line.startswith(("#", ";")):
            kind, sep, payload = line.partition(",")
            if kind not in {"DOMAIN", "DOMAIN-SUFFIX", "DOMAIN-KEYWORD",
                            "IP-CIDR", "IP-CIDR6", "PROCESS-NAME"} or not sep or not payload:
                raise ValueError(f"Check rule {rel}:{n}: {line}")
        compatible.append(line)
    url = CDN + "master/Clash/" + rel
    if compatible != lines:
        path = OUT / "rules" / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(compatible) + "\n", encoding="utf-8")
        url = CDN + "rm/" + path.as_posix()
    return {"type": "http", "behavior": "classical", "format": "text",
            "url": url, "path": "./ruleset/ACL4SSR/" + rel, "interval": 86400}


def convert(ini):
    groups, providers, rules = [], {}, []
    for line in ini.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith(("#", ";")) or line in {
                "[custom]", "enable_rule_generator=true", "overwrite_original_rules=true"}:
            continue
        key, _, value = line.partition("=")
        if key == "custom_proxy_group":
            groups.append(group(value))
        elif key == "ruleset":
            target, src = value.split(",", 1)
            if src.startswith("[]"):
                rule = "MATCH" if src == "[]FINAL" else src[2:]
                rules.append(f"{rule},{target}")
                continue
            match = re.fullmatch(r"(?:rules/ACL4SSR/|https://cdn\.jsdelivr\.net/gh/guyuuan/ACL4SSR@master/|"
                                 r"https://raw\.githubusercontent\.com/(?:ACL4SSR|guyuuan)/ACL4SSR/master/)"
                                 r"Clash/((?:Ruleset/)?[\w-]+\.list)", src)
            if not match:
                raise ValueError(src)
            rel = match[1]
            name = rel[:-5].replace("/", "_")
            providers[name] = dict(provider(ini.parents[1], rel))
            rules.append(f"RULE-SET,{name},{target}")
        else:
            raise ValueError(f"{ini}: {line}")
    return {"proxies": [], "proxy-groups": groups, "rule-providers": providers, "rules": rules}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("clash", nargs="?", type=Path, default=Path("Clash"))
    args = parser.parse_args()
    files = sorted((args.clash / "config").glob("*.ini"))
    if not files:
        parser.error("No INI files found under Clash/config")
    OUT.mkdir(exist_ok=True)
    scripts = OUT / "scripts"
    scripts.mkdir(exist_ok=True)
    template = Path(__file__).with_name("mihomo.template.js").read_text(encoding="utf-8")
    for ini in files:
        config = convert(ini)
        data = yaml.safe_dump(config, allow_unicode=True, sort_keys=False, width=2000)
        (OUT / (ini.stem + ".yaml")).write_text(data, encoding="utf-8")
        routing = {k: v for k, v in config.items() if k != "proxies"}
        literal = json.dumps(routing, ensure_ascii=False, indent=2).replace("\n", "\n  ")
        script = template.replace("{ /* ACL4SSR_TEMPLATE */ }", literal)
        (scripts / (ini.stem + ".js")).write_text(script, encoding="utf-8")
    print(f"Generated {len(files)} YAML and JS pairs")
