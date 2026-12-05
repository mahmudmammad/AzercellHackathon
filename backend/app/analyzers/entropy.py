"""High-entropy string detection (possible secrets) in strings.xml and Java constants."""

import re

from app.analyzers.base import (
    ScanContext,
    finding_id,
    make_snippet,
    mask_secret,
    shannon_entropy,
)
from app.models import Finding

JAVA_STRING = re.compile(r'(?:final\s+)?String\s+\w+\s*=\s*"([A-Za-z0-9+/=_\-]{20,120})"')
XML_STRING = re.compile(r'<string name="([^"]+)">([A-Za-z0-9+/=_\-]{20,120})</string>')
SKIP_NAMES = re.compile(r"google_app_id|gcm_defaultSenderId|default_web_client_id|com\.", re.I)
MAX_FINDINGS = 15
MIN_ENTROPY = 4.2


def looks_random(value: str) -> bool:
    if shannon_entropy(value) < MIN_ENTROPY:
        return False
    has_upper = any(c.isupper() for c in value)
    has_lower = any(c.islower() for c in value)
    has_digit = any(c.isdigit() for c in value)
    return has_digit and (has_upper or has_lower) and not value.isdigit()


class EntropyAnalyzer:
    name = "entropy"
    checks = {"SECRET_HIGH_ENTROPY": "MASVS-STORAGE-1"}

    def run(self, ctx: ScanContext) -> list[Finding]:
        out: list[Finding] = []
        sources = [("java", JAVA_STRING, 1)] + [("xml", XML_STRING, 2)]
        for target, pattern, group in sources:
            for rel, path in ctx.files(target):
                if target == "xml" and not rel.endswith("res/values/strings.xml"):
                    continue
                text = ctx.text(path)
                lines = text.splitlines()
                for m in pattern.finditer(text):
                    if target == "xml" and SKIP_NAMES.search(m.group(1)):
                        continue
                    value = m.group(group)
                    if not looks_random(value):
                        continue
                    line = text.count("\n", 0, m.start()) + 1
                    out.append(
                        Finding(
                            id=finding_id("SECRET_HIGH_ENTROPY", rel, line),
                            rule_id="SECRET_HIGH_ENTROPY",
                            title="High-entropy string (possible secret)",
                            severity="medium",
                            masvs="MASVS-STORAGE-1",
                            mastg_ref="MASTG-TEST-0012",
                            file=rel,
                            line=line,
                            snippet=make_snippet(lines, line).replace(value, mask_secret(value)),
                            evidence=mask_secret(value),
                            description="A long random-looking string is embedded in the app. It "
                            "may be an API key, token or encryption key.",
                            recommendation="If this is a secret, remove it from the app and fetch "
                            "it from your backend or generate it in the Android Keystore.",
                            fix_kotlin="val apiKey = BuildConfig.API_KEY // restrict server-side",
                            confidence="low",
                        )
                    )
                    if len(out) >= MAX_FINDINGS:
                        return out
        return out
