"""App-wide absence checks: no root/tamper detection, no certificate pinning (info-level)."""

import re

from app.analyzers.base import ScanContext, finding_id
from app.models import Finding

ROOT_HINTS = re.compile(
    r"RootBeer|isDeviceRooted|isRooted|/system/xbin/su|Superuser\.apk|test-keys|"
    r"SafetyNet|PlayIntegrity|IntegrityManager|frida",
    re.I,
)
PINNING_HINTS = re.compile(r"CertificatePinner|<pin-set|<pin digest|TrustKit|PinningTrustManager")


class ResilienceAnalyzer:
    name = "resilience"
    checks = {
        "RESILIENCE_NO_ROOT_DETECTION": "MASVS-RESILIENCE-1",
        "NET_NO_PINNING": "MASVS-NETWORK-2",
    }

    def run(self, ctx: ScanContext) -> list[Finding]:
        if not ctx.java_root:
            return []
        root_found = pin_found = False
        for target in ("java", "xml"):
            for _, path in ctx.files(target):
                text = ctx.text(path)
                root_found = root_found or bool(ROOT_HINTS.search(text))
                pin_found = pin_found or bool(PINNING_HINTS.search(text))
                if root_found and pin_found:
                    return []
        out: list[Finding] = []
        if not root_found:
            out.append(
                Finding(
                    id=finding_id("RESILIENCE_NO_ROOT_DETECTION", None, None),
                    rule_id="RESILIENCE_NO_ROOT_DETECTION",
                    title="No root or tamper detection found",
                    severity="info",
                    masvs="MASVS-RESILIENCE-1",
                    mastg_ref="MASTG-TEST-0045",
                    description="No checks for rooted devices, hooking frameworks (Frida) or app "
                    "integrity were found. High-value apps (banking, payments) should detect them.",
                    recommendation="Use Play Integrity API server-side and add on-device checks "
                    "(e.g. the Panopticon Protect SDK).",
                    fix_kotlin="val result = Panopticon.protect(context).check()\n"
                    "if (result.isRooted || result.isHooked) showWarningAndLimitFeatures()",
                    confidence="medium",
                )
            )
        if not pin_found:
            out.append(
                Finding(
                    id=finding_id("NET_NO_PINNING", None, None),
                    rule_id="NET_NO_PINNING",
                    title="No certificate pinning found",
                    severity="info",
                    masvs="MASVS-NETWORK-2",
                    mastg_ref="MASTG-TEST-0022",
                    description="The app does not pin its server certificates, so a trusted but "
                    "malicious CA (or a user-installed one) could intercept traffic.",
                    recommendation="Pin your API's public key with OkHttp CertificatePinner or a "
                    "<pin-set> in network_security_config.xml.",
                    fix_kotlin="val pinner = CertificatePinner.Builder()\n"
                    '    .add("api.example.com", "sha256/<base64-spki-hash>")\n    .build()\n'
                    "val client = OkHttpClient.Builder().certificatePinner(pinner).build()",
                    confidence="medium",
                )
            )
        return out
