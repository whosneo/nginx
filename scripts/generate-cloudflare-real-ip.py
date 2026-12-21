#!/usr/bin/env python3
"""Generate the Nginx Cloudflare real-IP snippet from Cloudflare's official API.

Run during image build (or manually from the repository root).
Fails closed if the API response is unsuccessful, malformed, empty, or contains
invalid/duplicate CIDRs; the existing output file is only replaced on success.
"""
import ipaddress
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

API_URL = "https://api.cloudflare.com/client/v4/ips"
DEFAULT_OUTPUT = Path("snippets/cloudflare-real-ip.conf")


def fetch_payload():
    last_error = None
    for attempt in range(1, 4):
        try:
            req = urllib.request.Request(
                API_URL,
                headers={
                    "Accept": "application/json",
                    "User-Agent": "whosneo-nginx-build/1.0",
                },
            )
            with urllib.request.urlopen(req, timeout=20) as response:
                return json.loads(response.read().decode("utf-8"))
        except Exception as exc:  # noqa: BLE001 - retry all network/HTTP/JSON failures
            last_error = exc
            if attempt < 3:
                time.sleep(attempt * 2)
    raise SystemExit(f"failed to fetch {API_URL} after retries: {last_error}")


def normalize_cidrs(items, version):
    if not isinstance(items, list) or not items:
        raise SystemExit(f"cloudflare API returned empty/invalid IPv{version} list")
    result = []
    seen = set()
    for raw in items:
        if not isinstance(raw, str) or not raw.strip():
            raise SystemExit(f"invalid IPv{version} CIDR entry: {raw!r}")
        cidr = raw.strip()
        try:
            network = ipaddress.ip_network(cidr, strict=True)
        except ValueError as exc:
            raise SystemExit(f"invalid IPv{version} CIDR {cidr!r}: {exc}") from exc
        if network.version != version:
            raise SystemExit(f"expected IPv{version} CIDR, got {cidr!r}")
        canonical = str(network)
        if canonical in seen:
            continue
        seen.add(canonical)
        result.append(canonical)
    if not result:
        raise SystemExit(f"no usable IPv{version} CIDRs after validation")
    return result


def main():
    output = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_OUTPUT
    payload = fetch_payload()
    if not isinstance(payload, dict) or payload.get("success") is not True:
        raise SystemExit(f"cloudflare API returned unsuccessful response: {payload!r}")
    result = payload.get("result")
    if not isinstance(result, dict):
        raise SystemExit("cloudflare API response missing result object")
    v4 = normalize_cidrs(result.get("ipv4_cidrs"), 4)
    v6 = normalize_cidrs(result.get("ipv6_cidrs"), 6)

    lines = [
        "# Restore real client IP behind Cloudflare (http context).",
        "# Generated from https://api.cloudflare.com/client/v4/ips during image build; do not edit manually.",
        "# Firewall Cloudflare-only rules are managed separately.",
    ]
    lines.extend(f"set_real_ip_from {cidr};" for cidr in v4 + v6)
    lines.append("real_ip_header CF-Connecting-IP;")
    content = "\n".join(lines) + "\n"

    output.parent.mkdir(parents=True, exist_ok=True)
    tmp = output.with_name(output.name + ".tmp")
    tmp.write_text(content, encoding="utf-8")
    tmp.replace(output)
    print(f"wrote {output}: {len(v4)} IPv4 + {len(v6)} IPv6 CIDRs")


if __name__ == "__main__":
    main()
