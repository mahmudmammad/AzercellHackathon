from pathlib import Path

from app.analyzers.base import ScanContext
from app.analyzers.manifest import ManifestAnalyzer, extract_app_info, parse_manifest

MANIFEST = """<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="com.example.bank">
    <uses-permission android:name="android.permission.READ_SMS"/>
    <application android:allowBackup="true" android:debuggable="true" android:label="Bank"
                 android:usesCleartextTraffic="true">
        <activity android:name="com.example.bank.Main">
            <intent-filter><action android:name="android.intent.action.MAIN"/></intent-filter>
        </activity>
        <activity android:name="com.example.bank.Transfer" android:exported="true"/>
        <activity android:name="com.example.bank.Private" android:exported="false"/>
        <provider android:name="com.example.bank.Data" android:exported="true"
                  android:authorities="x"/>
    </application>
</manifest>
"""


def make_ctx(tmp_path: Path, manifest: str = MANIFEST) -> ScanContext:
    apktool = tmp_path / "apktool"
    apktool.mkdir()
    (apktool / "AndroidManifest.xml").write_text(manifest)
    (apktool / "apktool.yml").write_text(
        "sdkInfo:\n  minSdkVersion: '15'\n  targetSdkVersion: '22'\n"
    )
    jadx = tmp_path / "jadx" / "sources" / "com" / "example"
    jadx.mkdir(parents=True)
    (jadx / "A.java").write_text("class A {}")
    ctx = ScanContext(apk_path=tmp_path / "a.apk", apktool_dir=apktool, jadx_dir=tmp_path / "jadx")
    ctx.manifest = parse_manifest(ctx)
    return ctx


def test_manifest_findings(tmp_path: Path) -> None:
    ids = {f.rule_id for f in ManifestAnalyzer().run(make_ctx(tmp_path))}
    assert {
        "MANIFEST_DEBUGGABLE",
        "MANIFEST_ALLOW_BACKUP",
        "MANIFEST_CLEARTEXT",
        "MANIFEST_EXPORTED_ACTIVITY",
        "MANIFEST_EXPORTED_PROVIDER",
        "MANIFEST_MIN_SDK",
        "MANIFEST_UNUSED_DANGEROUS_PERMISSION",
    } <= ids


def test_launcher_and_private_not_flagged(tmp_path: Path) -> None:
    titles = [f.title for f in ManifestAnalyzer().run(make_ctx(tmp_path))]
    assert not any(t.endswith(": Main") or t.endswith(": Private") for t in titles)


def test_clean_manifest(tmp_path: Path) -> None:
    clean = (
        '<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="a">'
        '<application android:allowBackup="false"/></manifest>'
    )
    ctx = make_ctx(tmp_path, clean)
    ids = {f.rule_id for f in ManifestAnalyzer().run(ctx)}
    assert ids == {"MANIFEST_MIN_SDK"}


def test_app_info(tmp_path: Path) -> None:
    info = extract_app_info(make_ctx(tmp_path), "abc", "bank.apk")
    assert info.package == "com.example.bank" and info.app_name == "Bank" and info.min_sdk == 15


DEEPLINK_MANIFEST = """<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="a">
  <application android:allowBackup="false">
    <activity android:name="a.Deep" android:exported="true">
      <intent-filter>
        <action android:name="android.intent.action.VIEW"/>
        <category android:name="android.intent.category.BROWSABLE"/>
        <data android:scheme="myapp" android:host="open"/>
      </intent-filter>
    </activity>
    <activity android:name="a.Web" android:exported="true">
      <intent-filter>
        <action android:name="android.intent.action.VIEW"/>
        <category android:name="android.intent.category.BROWSABLE"/>
        <data android:scheme="https" android:host="example.com"/>
      </intent-filter>
    </activity>
    <activity android:name="a.Verified" android:exported="true">
      <intent-filter android:autoVerify="true">
        <action android:name="android.intent.action.VIEW"/>
        <category android:name="android.intent.category.BROWSABLE"/>
        <data android:scheme="https" android:host="example.com"/>
      </intent-filter>
    </activity>
    <activity android:name="com.google.firebase.auth.internal.GenericIdpActivity">
      <intent-filter>
        <category android:name="android.intent.category.BROWSABLE"/>
        <data android:scheme="genericidp"/>
      </intent-filter>
    </activity>
    <provider android:name="androidx.core.content.FileProvider" android:authorities="a.fp"
              android:exported="false" android:grantUriPermissions="true">
      <meta-data android:name="android.support.FILE_PROVIDER_PATHS"
                 android:resource="@xml/provider_paths"/>
    </provider>
  </application>
</manifest>
"""


def test_deeplinks(tmp_path: Path) -> None:
    found = [f for f in ManifestAnalyzer().run(make_ctx(tmp_path, DEEPLINK_MANIFEST))]
    deep = {f.title.split(": ")[-1]: f for f in found if f.rule_id == "MANIFEST_DEEPLINK"}
    assert set(deep) == {"Deep", "Web"}  # verified App Link and library activity skipped
    assert deep["Deep"].severity == "low"
    assert deep["Web"].severity == "medium"


def _provider_ctx(tmp_path: Path, paths_xml: str) -> ScanContext:
    ctx = make_ctx(tmp_path, DEEPLINK_MANIFEST)
    assert ctx.apktool_dir
    (ctx.apktool_dir / "res" / "xml").mkdir(parents=True)
    (ctx.apktool_dir / "res" / "xml" / "provider_paths.xml").write_text(paths_xml)
    return ctx


def test_fileprovider_root_path(tmp_path: Path) -> None:
    ctx = _provider_ctx(tmp_path, '<paths><root-path name="root" path="/"/></paths>')
    hits = [
        f for f in ManifestAnalyzer().run(ctx) if f.rule_id == "MANIFEST_FILEPROVIDER_BROAD_PATHS"
    ]
    assert len(hits) == 1
    assert hits[0].severity == "high"
    assert hits[0].file == "res/xml/provider_paths.xml" and hits[0].line == 1


def test_fileprovider_whole_dir_and_narrow(tmp_path: Path) -> None:
    ctx = _provider_ctx(
        tmp_path,
        '<paths>\n<files-path name="all" path="/"/>\n<cache-path name="img" path="images/"/>\n</paths>',
    )
    hits = [
        f for f in ManifestAnalyzer().run(ctx) if f.rule_id == "MANIFEST_FILEPROVIDER_BROAD_PATHS"
    ]
    assert [(h.severity, h.line) for h in hits] == [("medium", 2)]


def test_fileprovider_narrow_only(tmp_path: Path) -> None:
    ctx = _provider_ctx(tmp_path, '<paths><files-path name="s" path="shared/"/></paths>')
    assert not [
        f for f in ManifestAnalyzer().run(ctx) if f.rule_id == "MANIFEST_FILEPROVIDER_BROAD_PATHS"
    ]
