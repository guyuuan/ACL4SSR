"""Check generated templates, optionally using a local Mihomo and GeoIP database."""
import argparse
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import yaml

from generate_mihomo import OUT, CDN

REGIONS = {"香港": "🇭🇰 01", "台湾": "tw02", "日本": "JP 03", "狮城": "🇸🇬 04",
           "美国": "US-05", "韩国": "韩国 06", "欧洲": "London 07"}


def check(path, clash, home, binary):
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    groups = data["proxy-groups"]
    names = {g["name"] for g in groups}
    valid = names | {"DIRECT", "REJECT"}
    assert data["proxies"] == [] and len(names) == len(groups) > 0
    source = (clash / "config" / (path.stem + ".ini")).read_text(encoding="utf-8-sig").splitlines()
    original = [line.strip().split("=", 1)[1] for line in source if line.strip().startswith("custom_proxy_group=")]
    assert [(g["name"], g["type"]) for g in groups] == [tuple(row.split("`")[:2]) for row in original], path
    targets = [line.strip()[8:].split(",")[0] for line in source if line.strip().startswith("ruleset=")]
    assert [rule.split(",")[-1] for rule in data["rules"]] == targets, path
    for g in groups:
        assert set(g.get("proxies", [])) <= valid
        assert g.get("proxies") or g.get("include-all-proxies")
        if g.get("include-all-proxies"):
            assert g["empty-fallback"] == "REJECT"
        if "filter" in g:
            regex = re.compile(g["filter"])
            for region, sample in REGIONS.items():
                if g["name"].endswith(region + "节点"):
                    assert [s for s in REGIONS.values() if regex.search(s)] == [sample]
    providers = data["rule-providers"]
    for rule in data["rules"]:
        fields = rule.split(",")
        assert fields[-1] in valid, rule
        if fields[0] == "RULE-SET":
            assert fields[1] in providers, rule
    assert data["rules"][-1].startswith("MATCH,")
    for p in providers.values():
        assert p["url"].startswith((CDN + "master/Clash/", CDN + "rm/Sub-Store/rules/")), p["url"]
        rel = p["url"].removeprefix(CDN)
        src = clash / rel.removeprefix("master/Clash/") if rel.startswith("master/Clash/") else Path(rel.removeprefix("rm/"))
        assert src.stat().st_size > 0, src
        dest = home / p["path"]
        dest.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(src, dest)
    script = OUT / "scripts" / (path.stem + ".js")
    test = Path(__file__).with_name("validate_script.js")
    outputs = subprocess.check_output(
        ["node", test, script], text=True,
        input=json.dumps({"template": data, "regions": REGIONS}),
    )
    if binary:
        config = home / "config.yaml"
        nodes = [dict(name=s, type="socks5", server="127.0.0.1", port=1080)
                 for s in REGIONS.values()]
        nodes[0] = {"name": nodes[0]["name"], "type": "vless", "server": "127.0.0.1",
                    "port": 443, "uuid": "00000000-0000-4000-8000-000000000001",
                    "tls": True, "flow": "xtls-rprx-vision", "servername": "example.org",
                    "client-fingerprint": "chrome",
                    "reality-opts": {"public-key": "AQ" + "A"*41, "short-id": "12345678"}}
        cases = [data, {**data, "proxies": nodes}, *json.loads(outputs)]
        for case in cases:
            config.write_text(yaml.safe_dump(case, allow_unicode=True), encoding="utf-8")
            r = subprocess.run([binary, "-t", "-d", str(home)], capture_output=True, text=True)
            if r.returncode:
                raise RuntimeError(f"{path}: {r.stdout}{r.stderr}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("clash", nargs="?", type=Path, default=Path("Clash"))
    parser.add_argument("--mihomo")
    parser.add_argument("--mmdb", type=Path)
    args = parser.parse_args()
    paths = sorted(OUT.glob("*.yaml"))
    assert paths and {p.stem for p in paths} == {p.stem for p in (args.clash / "config").glob("*.ini")}
    assert {p.stem for p in paths} == {p.stem for p in (OUT / "scripts").glob("*.js")}
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        if args.mmdb:
            shutil.copyfile(args.mmdb, home / "Country.mmdb")
        for path in paths:
            check(path, args.clash, home, args.mihomo)
    print(f"Validated {len(paths)} YAML and JS pairs, {5*len(paths) if args.mihomo else 0} Mihomo checks")
