"""AndroidManifest.xml checks (MASVS-PLATFORM, MASVS-RESILIENCE, MASVS-CODE)."""

import re
from collections.abc import Callable
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

from app.analyzers.base import (
    ANDROID_NS,
    LIBRARY_PREFIXES,
    ScanContext,
    finding_id,
    make_snippet,
    read_text,
)
from app.models import AppInfo, Finding, Severity

A = ANDROID_NS
MANIFEST_REL = "AndroidManifest.xml"
AddFn = Callable[..., Any]

# dangerous permission -> code hints that indicate it is actually used
DANGEROUS_PERMISSIONS: dict[str, list[str]] = {
    "READ_SMS": ["content://sms", "Telephony.Sms", "SmsMessage"],
    "SEND_SMS": ["SmsManager"],
    "RECEIVE_SMS": ["SMS_RECEIVED", "SmsMessage"],
    "READ_CONTACTS": ["ContactsContract"],
    "WRITE_CONTACTS": ["ContactsContract"],
    "READ_CALL_LOG": ["CallLog"],
    "CALL_PHONE": ["ACTION_CALL", "tel:"],
    "READ_PHONE_STATE": ["TelephonyManager", "getDeviceId"],
    "CAMERA": ["Camera", "CameraX", "MediaStore.ACTION_IMAGE_CAPTURE"],
    "RECORD_AUDIO": ["AudioRecord", "MediaRecorder", "SpeechRecognizer"],
    "ACCESS_FINE_LOCATION": ["LocationManager", "FusedLocation", "getLastLocation"],
    "ACCESS_COARSE_LOCATION": ["LocationManager", "FusedLocation", "getLastLocation"],
    "ACCESS_BACKGROUND_LOCATION": ["LocationManager", "FusedLocation"],
    "READ_EXTERNAL_STORAGE": ["Environment.getExternal", "getExternalStorage", "MediaStore"],
    "WRITE_EXTERNAL_STORAGE": ["Environment.getExternal", "getExternalStorage", "MediaStore"],
    "READ_CALENDAR": ["CalendarContract"],
    "WRITE_CALENDAR": ["CalendarContract"],
    "BODY_SENSORS": ["Sensor.TYPE_HEART_RATE", "SensorManager"],
    "GET_ACCOUNTS": ["AccountManager"],
}


def parse_manifest(ctx: ScanContext) -> ET.Element | None:
    if not ctx.apktool_dir:
        return None
    path = ctx.apktool_dir / MANIFEST_REL
    if not path.is_file():
        return None
    try:
        return ET.parse(path).getroot()
    except ET.ParseError:
        return None


def _sdk_from_apktool_yml(apktool_dir: Path | None) -> tuple[int | None, int | None]:
    if not apktool_dir or not (apktool_dir / "apktool.yml").is_file():
        return None, None
    text = read_text(apktool_dir / "apktool.yml")
    mn = re.search(r"minSdkVersion:\s*'?(\d+)", text)
    tg = re.search(r"targetSdkVersion:\s*'?(\d+)", text)
    return (int(mn.group(1)) if mn else None, int(tg.group(1)) if tg else None)


def _resolve_string(apktool_dir: Path | None, value: str | None) -> str | None:
    if not value or not value.startswith("@string/") or not apktool_dir:
        return value
    strings = apktool_dir / "res" / "values" / "strings.xml"
    if not strings.is_file():
        return value
    name = value.split("/", 1)[1]
    try:
        for el in ET.parse(strings).getroot().iter("string"):
            if el.get("name") == name:
                return el.text or value
    except ET.ParseError:
        pass
    return value


def extract_app_info(ctx: ScanContext, sha256: str, file_name: str) -> AppInfo:
    info = AppInfo(sha256=sha256, file_name=file_name)
    root = ctx.manifest
    min_sdk, target_sdk = _sdk_from_apktool_yml(ctx.apktool_dir)
    info.min_sdk, info.target_sdk = min_sdk, target_sdk
    if root is None:
        return info
    info.package = root.get("package")
    info.version_name = root.get(f"{A}versionName")
    info.version_code = root.get(f"{A}versionCode")
    if ctx.apktool_dir:
        yml = ctx.apktool_dir / "apktool.yml"
        if yml.is_file():
            text = read_text(yml)
            vn = re.search(r"versionName:\s*'?([^'\n]+)", text)
            vc = re.search(r"versionCode:\s*'?(\d+)", text)
            info.version_name = info.version_name or (vn.group(1).strip() if vn else None)
            info.version_code = info.version_code or (vc.group(1) if vc else None)
        uses_sdk = root.find("uses-sdk")
        if uses_sdk is not None and info.min_sdk is None:
            v = uses_sdk.get(f"{A}minSdkVersion")
            info.min_sdk = int(v) if v and v.isdigit() else None
    app = root.find("application")
    if app is not None:
        info.app_name = _resolve_string(ctx.apktool_dir, app.get(f"{A}label"))
    return info


class ManifestAnalyzer:
    name = "manifest"
    checks = {
        "MANIFEST_DEBUGGABLE": "MASVS-RESILIENCE-4",
        "MANIFEST_ALLOW_BACKUP": "MASVS-STORAGE-2",
        "MANIFEST_CLEARTEXT": "MASVS-NETWORK-1",
        "MANIFEST_EXPORTED_ACTIVITY": "MASVS-PLATFORM-1",
        "MANIFEST_EXPORTED_ACTIVITY_ALIAS": "MASVS-PLATFORM-1",
        "MANIFEST_EXPORTED_SERVICE": "MASVS-PLATFORM-1",
        "MANIFEST_EXPORTED_RECEIVER": "MASVS-PLATFORM-1",
        "MANIFEST_EXPORTED_PROVIDER": "MASVS-PLATFORM-1",
        "MANIFEST_MIN_SDK": "MASVS-CODE-1",
        "MANIFEST_DANGEROUS_PERMISSION": "MASVS-PLATFORM-1",
        "MANIFEST_DEEPLINK": "MASVS-PLATFORM-1",
        "MANIFEST_FILEPROVIDER_BROAD_PATHS": "MASVS-PLATFORM-1",
        "MANIFEST_UNUSED_DANGEROUS_PERMISSION": "MASVS-PLATFORM-1",
    }

    def run(self, ctx: ScanContext) -> list[Finding]:
        root = ctx.manifest
        apktool_dir = ctx.apktool_dir
        if root is None or apktool_dir is None:
            return []
        text = read_text(apktool_dir / MANIFEST_REL)
        lines = text.splitlines()
        min_sdk, target_sdk = _sdk_from_apktool_yml(apktool_dir)
        findings: list[Finding] = []

        def add(
            rule_id: str,
            title: str,
            severity: Severity,
            masvs: str,
            needle: str,
            description: str,
            recommendation: str,
            fix: str | None = None,
            mastg: str | None = None,
            evidence: str | None = None,
            file: str = MANIFEST_REL,
        ) -> None:
            src = text if file == MANIFEST_REL else read_text(apktool_dir / file)
            src_lines = lines if file == MANIFEST_REL else src.splitlines()
            idx = src.find(needle) if needle else -1
            line = src.count("\n", 0, idx) + 1 if idx >= 0 else None
            findings.append(
                Finding(
                    id=finding_id(rule_id, f"{file}#{needle}", line),
                    rule_id=rule_id,
                    title=title,
                    severity=severity,
                    masvs=masvs,
                    mastg_ref=mastg,
                    file=file,
                    line=line,
                    snippet=make_snippet(src_lines, line, 2) if line else None,
                    evidence=evidence or needle or None,
                    description=description,
                    recommendation=recommendation,
                    fix_kotlin=fix,
                    confidence="high",
                )
            )

        app = root.find("application")
        if app is not None:
            if app.get(f"{A}debuggable") == "true":
                add(
                    "MANIFEST_DEBUGGABLE",
                    "App is debuggable",
                    "high",
                    "MASVS-RESILIENCE-4",
                    'android:debuggable="true"',
                    "Anyone with the APK can attach a debugger, inspect memory and change "
                    "app behavior at runtime.",
                    "Remove android:debuggable; Gradle sets it to false for release builds.",
                    "// build.gradle.kts\nbuildTypes { release { isDebuggable = false } }",
                    "MASTG-TEST-0039",
                )
            backup = app.get(f"{A}allowBackup")
            has_rules = app.get(f"{A}fullBackupContent") or app.get(f"{A}dataExtractionRules")
            if backup != "false" and not has_rules:
                add(
                    "MANIFEST_ALLOW_BACKUP",
                    "App data can be backed up",
                    "medium",
                    "MASVS-STORAGE-2",
                    'android:allowBackup="true"' if backup else "<application",
                    "App data (databases, shared preferences) can be extracted with "
                    "`adb backup` or cloud backup, including any tokens stored there.",
                    'Set android:allowBackup="false" or define dataExtractionRules that '
                    "exclude sensitive files.",
                    '<application android:allowBackup="false"\n'
                    '    android:dataExtractionRules="@xml/data_extraction_rules" ...>',
                    "MASTG-TEST-0009",
                )
            if app.get(f"{A}usesCleartextTraffic") == "true":
                add(
                    "MANIFEST_CLEARTEXT",
                    "Cleartext traffic allowed",
                    "high",
                    "MASVS-NETWORK-1",
                    'android:usesCleartextTraffic="true"',
                    "The app explicitly allows unencrypted HTTP connections.",
                    "Remove usesCleartextTraffic and use HTTPS everywhere.",
                    '<application android:usesCleartextTraffic="false" ...>',
                    "MASTG-TEST-0020",
                )
            self._exported(app, target_sdk, add)
            self._deeplinks(app, add)
            self._file_providers(apktool_dir, app, add)

        if min_sdk is not None and min_sdk < 23:
            add(
                "MANIFEST_MIN_SDK",
                f"Supports outdated Android (minSdk {min_sdk})",
                "medium",
                "MASVS-CODE-1",
                "",
                "Android versions below 6.0 lack runtime permissions, modern TLS defaults "
                "and many security patches.",
                "Raise minSdk to at least 23 (ideally 26+).",
                "// build.gradle.kts\ndefaultConfig { minSdk = 26 }",
                "MASTG-TEST-0036",
                evidence=f"minSdkVersion={min_sdk}",
            )

        self._permissions(ctx, root, add)
        return findings

    @staticmethod
    def _exported(app: ET.Element, target_sdk: int | None, add: AddFn) -> None:
        for tag in ("activity", "activity-alias", "service", "receiver", "provider"):
            for comp in app.findall(tag):
                name = comp.get(f"{A}name", "?")
                exported = comp.get(f"{A}exported")
                has_filter = comp.find("intent-filter") is not None
                is_exported = exported == "true" or (
                    exported is None
                    and (has_filter or (tag == "provider" and (target_sdk or 0) < 17))
                )
                if not is_exported or comp.get(f"{A}permission"):
                    continue
                if tag == "provider" and comp.get(f"{A}readPermission"):
                    continue
                actions = [a.get(f"{A}name", "") for a in comp.iter("action")]
                if "android.intent.action.MAIN" in actions:
                    continue  # launcher activity must be exported
                severity: Severity = "high" if tag == "provider" else "medium"
                add(
                    f"MANIFEST_EXPORTED_{tag.upper().replace('-', '_')}",
                    f"Exported {tag} without permission: {name.split('.')[-1]}",
                    severity,
                    "MASVS-PLATFORM-1",
                    f'android:name="{name}"',
                    f"The {tag} `{name}` can be started or queried by any app on the device. "
                    "If it handles sensitive actions or data, other apps can abuse it.",
                    'Set android:exported="false" unless other apps must use it; otherwise '
                    "protect it with a signature-level permission and validate all input.",
                    f'<{tag} android:name="{name}"\n    android:exported="false" />',
                    "MASTG-TEST-0029",
                )

    @staticmethod
    def _deeplinks(app: ET.Element, add: AddFn) -> None:
        """Browsable intent filters: any web page or app can open these screens with any data."""
        for tag in ("activity", "activity-alias"):
            for comp in app.findall(tag):
                name = comp.get(f"{A}name", "?")
                if name.replace(".", "/").startswith(LIBRARY_PREFIXES):
                    continue
                schemes: set[str] = set()
                unverified_web = False
                for flt in comp.findall("intent-filter"):
                    cats = {c.get(f"{A}name") for c in flt.findall("category")}
                    if "android.intent.category.BROWSABLE" not in cats:
                        continue
                    found = {d.get(f"{A}scheme", "") for d in flt.findall("data")} - {""}
                    schemes |= found
                    if found & {"http", "https"} and flt.get(f"{A}autoVerify") != "true":
                        unverified_web = True
                custom = sorted(schemes - {"http", "https"})
                if not custom and not unverified_web:
                    continue
                short = name.split(".")[-1]
                kinds = [f"{s}://" for s in custom]
                if unverified_web:
                    kinds.append("unverified http(s) links")
                add(
                    "MANIFEST_DEEPLINK",
                    f"Deep link entry point: {short}",
                    "medium" if unverified_web else "low",
                    "MASVS-PLATFORM-1",
                    f'android:name="{name}"',
                    f"`{short}` can be opened from any web page or app ({', '.join(kinds)}), with "
                    "parameters chosen by the attacker. Custom schemes can also be claimed by "
                    "another app, and unverified http(s) links let other apps intercept them. "
                    "Every parameter must be treated as untrusted input.",
                    "Use verified App Links (https + autoVerify + assetlinks.json) instead of "
                    "custom schemes, and validate every parameter before using it (no URLs, file "
                    "paths or Intents taken from the link).",
                    '<intent-filter android:autoVerify="true">\n'
                    '    <action android:name="android.intent.action.VIEW" />\n'
                    '    <category android:name="android.intent.category.DEFAULT" />\n'
                    '    <category android:name="android.intent.category.BROWSABLE" />\n'
                    '    <data android:scheme="https" android:host="app.example.com" />\n'
                    "</intent-filter>\n"
                    "// In the activity: allow-list the values you accept\n"
                    'val page = intent.data?.getQueryParameter("page")\n'
                    "    ?.takeIf { it in ALLOWED_PAGES }",
                    "MASTG-TEST-0028",
                    evidence=", ".join(kinds),
                )

    @staticmethod
    def _file_providers(apktool_dir: Path, app: ET.Element, add: AddFn) -> None:
        """FileProvider paths that share a whole directory tree (or the whole filesystem)."""
        for prov in app.findall("provider"):
            for meta in prov.findall("meta-data"):
                res = meta.get(f"{A}resource", "")
                if meta.get(f"{A}name") != "android.support.FILE_PROVIDER_PATHS":
                    continue
                if not res.startswith("@xml/"):
                    continue
                rel = f"res/xml/{res[5:]}.xml"
                path = apktool_dir / rel
                if not path.is_file():
                    continue
                try:
                    paths_root = ET.fromstring(read_text(path))
                except ET.ParseError:
                    continue
                reported: set[str] = set()
                for el in paths_root:
                    tag = el.tag if isinstance(el.tag, str) else ""
                    value = (el.get("path") or el.get(f"{A}path") or "").strip()
                    if tag in reported or not tag.endswith("-path"):
                        continue
                    if tag == "root-path":
                        severity: Severity = "high"
                        what = "the whole device filesystem"
                    elif value in ("", ".", "/"):
                        severity = "medium"
                        what = f"the entire <{tag}> directory"
                    else:
                        continue
                    reported.add(tag)
                    add(
                        "MANIFEST_FILEPROVIDER_BROAD_PATHS",
                        f"FileProvider shares {what}",
                        severity,
                        "MASVS-PLATFORM-1",
                        f"<{tag}",
                        f"The FileProvider configuration in {rel} can hand out URIs for "
                        f"{what}. Combined with an intent redirection or a mistake in what is "
                        "shared, other apps can read or overwrite private files such as "
                        "databases and tokens.",
                        "Share only a dedicated subdirectory (for example files/shared/) and "
                        "never use <root-path>.",
                        '<paths>\n    <files-path name="shared" path="shared/" />\n</paths>',
                        "MASTG-TEST-0029",
                        evidence=f'<{tag} path="{value}">',
                        file=rel,
                    )

    @staticmethod
    def _permissions(ctx: ScanContext, root: ET.Element, add: AddFn) -> None:
        perms = [p.get(f"{A}name", "") for p in root.findall("uses-permission")]
        code = None
        for perm in perms:
            short = perm.rsplit(".", 1)[-1]
            hints = DANGEROUS_PERMISSIONS.get(short)
            if hints is None:
                continue
            if code is None:
                code = "\n".join(ctx.text(p) for _, p in ctx.files("java")[:5000])
            used = any(h in code for h in hints) or short in code
            if not used and code:
                add(
                    "MANIFEST_UNUSED_DANGEROUS_PERMISSION",
                    f"Dangerous permission possibly unused: {short}",
                    "low",
                    "MASVS-PLATFORM-1",
                    f'android:name="{perm}"',
                    "The app requests a sensitive permission but no code using it was found. "
                    "Over-privileged apps increase the damage if they are compromised.",
                    "Remove permissions the app does not need.",
                    None,
                    "MASTG-TEST-0024",
                )
            else:
                add(
                    "MANIFEST_DANGEROUS_PERMISSION",
                    f"Dangerous permission: {short}",
                    "info",
                    "MASVS-PLATFORM-1",
                    f'android:name="{perm}"',
                    "The app requests a permission that gives access to sensitive user data.",
                    "Make sure it is required and requested at runtime with a clear rationale.",
                    None,
                    "MASTG-TEST-0024",
                )
