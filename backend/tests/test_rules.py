"""Every YAML rule gets a positive and a negative snippet."""

import pytest

from app.rules.loader import load_rules, match_rule_in_text

RULES = {r.id: r for r in load_rules()}

CASES: dict[str, tuple[str, str]] = {
    "SECRET_AWS_KEY": ('String k = "AKIAIOSFODNN7EXAMPLE";', 'String k = "AKIA_short";'),
    "SECRET_GOOGLE_API_KEY": (
        '<string name="maps">AIza' + 'SyA1234567890abcdefghijklmnopqrstuv</string>',
        '<string name="maps">AIza-too-short</string>',
    ),
    "SECRET_FIREBASE_URL": ('"https://my-app-123.firebaseio.com"', '"https://example.com"'),
    "SECRET_SLACK_TOKEN": ('"xox' + 'b-1234567890-abcdefghij"', '"xox-nope"'),
    "SECRET_STRIPE_KEY": (
        '"sk_' + 'live_abcdefghijklmnopqrstuvwx"',
        '"pk_' + 'live_abcdefghijklmnopqrstuvwx"',
    ),
    "SECRET_GITHUB_TOKEN": ('"ghp_' + "a" * 36 + '"', '"ghp_short"'),
    "SECRET_JWT": (
        '"eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.abcdefghijklmno"',
        '"eyJonlyone"',
    ),
    "SECRET_PRIVATE_KEY": ("-----BEGIN RSA PRIVATE KEY-----", "-----BEGIN PUBLIC KEY-----"),
    "SECRET_HARDCODED_CREDENTIAL": (
        'String password = "Dinesh@123$";',
        "String password = getPassword();",
    ),
    "SECRET_XML_CREDENTIAL": (
        '<string name="api_key">s3cr3tValue99</string>',
        '<string name="password_hint">Enter password</string>',
    ),
    "CRYPTO_ECB_MODE": ('Cipher.getInstance("AES");', 'Cipher.getInstance("AES/GCM/NoPadding");'),
    "CRYPTO_WEAK_CIPHER": (
        'Cipher.getInstance("DES/CBC/PKCS5Padding");',
        'Cipher.getInstance("AES/GCM/NoPadding");',
    ),
    "CRYPTO_WEAK_HASH": (
        'MessageDigest.getInstance("MD5");',
        'MessageDigest.getInstance("SHA-256");',
    ),
    "CRYPTO_HARDCODED_KEY": (
        'new SecretKeySpec("This is the super secret key 123".getBytes(), "AES")',
        'new SecretKeySpec(keyFromKeystore, "AES")',
    ),
    "CRYPTO_STATIC_IV": ("new IvParameterSpec(new byte[]{0,0,0,0})", "new IvParameterSpec(iv)"),
    "CRYPTO_HARDCODED_KEY_FIELD": (
        'String key = "This is the super secret key 123";\nnew SecretKeySpec(k, "AES");',
        'String key = "This is the super secret key 123";\nLog.d(key);',
    ),
    "CRYPTO_INSECURE_RANDOM": (
        "import java.util.Random;\nint x = new Random().nextInt();",
        "SecureRandom r = new SecureRandom();",
    ),
    "STORAGE_SHAREDPREFS_SENSITIVE": (
        'editor.putString("password", pwd);',
        'editor.putString("theme", "dark");',
    ),
    "STORAGE_WORLD_ACCESSIBLE": (
        "openFileOutput(f, Context.MODE_WORLD_READABLE);",
        "openFileOutput(f, Context.MODE_PRIVATE);",
    ),
    "STORAGE_EXTERNAL": (
        "File d = Environment.getExternalStorageDirectory();",
        "File d = context.getFilesDir();",
    ),
    "STORAGE_SQLITE_UNENCRYPTED": (
        "class Db extends SQLiteOpenHelper {",
        "import net.sqlcipher.database.*;\nclass Db extends SQLiteOpenHelper {",
    ),
    "STORAGE_LOG_SENSITIVE": ('Log.d("tag", "password: " + pwd);', 'Log.d("tag", "clicked");'),
    "NET_TRUST_ALL_CERTS": (
        "public void checkServerTrusted(X509Certificate[] c, String a) throws CertificateException {\n}",
        "public void checkServerTrusted(X509Certificate[] c, String a) {\n  delegate.check(c, a);\n}",
    ),
    "NET_HOSTNAME_VERIFIER_ALLOW_ALL": (
        "public boolean verify(String h, SSLSession s) {\n    return true;\n}",
        "public boolean verify(String h, SSLSession s) {\n    return h.equals(HOST);\n}",
    ),
    "NET_CLEARTEXT_URL": (
        'String u = "http://mybank.com/login";',
        'String ns = "http://schemas.android.com/apk/res/android";',
    ),
    "NET_NSC_CLEARTEXT": (
        '<base-config cleartextTrafficPermitted="true">',
        '<base-config cleartextTrafficPermitted="false">',
    ),
    "NET_NSC_USER_CA": ('<certificates src="user" />', '<certificates src="system" />'),
    "CODE_WEBVIEW_JS_INTERFACE": (
        's.setJavaScriptEnabled(true);\nw.addJavascriptInterface(o, "x");',
        's.setJavaScriptEnabled(false);\nw.addJavascriptInterface(o, "x");',
    ),
    "CODE_WEBVIEW_FILE_ACCESS": ("s.setAllowFileAccess(true);", "s.setAllowFileAccess(false);"),
    "CODE_WEBVIEW_JS_ENABLED": ("s.setJavaScriptEnabled(true);", "s.setJavaScriptEnabled(false);"),
    "STORAGE_TEMP_FILE": (
        'File f = File.createTempFile("uinfo", "tmp", dir);',
        "File f = new File(dir, name);",
    ),
    "SECRET_HARDCODED_COMPARE": (
        'if (hckey.getText().toString().equals("vendorsecretkey")) {',
        "if (hckey.getText().toString().equals(expected)) {",
    ),
    "CODE_SQL_INJECTION": (
        """db.rawQuery("SELECT * FROM u WHERE user = '" + q + "'", null);""",
        'db.rawQuery("SELECT * FROM u WHERE user = ?", new String[]{q});',
    ),
    "CODE_WEBVIEW_UNTRUSTED_URL": (
        "wview.loadUrl(uriText.getText().toString());",
        'wview.loadUrl("https://example.com");',
    ),
    # Fake tokens are assembled at runtime so secret scanners don't flag this file
    "SECRET_AWS_SECRET_KEY": (
        'private final String aws_secret_access_key = "' + "Ab1/" * 10 + '";',
        'private final String aws_secret_access_key = "short";',
    ),
    "SECRET_OPENAI_KEY": (
        'String openAIApiKey = "sk-' + "abcdef1234567890" * 3 + '";',
        'String css = "sk-short";',
    ),
    "SECRET_ANTHROPIC_KEY": ('"sk-ant-' + "api03-" + "A" * 90 + '"', '"sk-ant-short"'),
    "SECRET_SAAS_TOKEN": ('"SG.' + "a" * 22 + "." + "b" * 43 + '"', '"SG.short"'),
    "SECRET_CREDENTIAL_IN_TEXT": (
        'view.setText("API Key: 123secretapikey123\\nAPI Password: p@ssword");',
        'view.setText("Password: " + masked);',
    ),
    "STORAGE_CLIPBOARD": (
        'clipboard.setPrimaryClip(ClipData.newPlainText("pin", pin));',
        "ClipData clip = clipboard.getPrimaryClip();",
    ),
    "PLATFORM_INTENT_REDIRECTION": (
        'Intent next = (Intent) getIntent().getParcelableExtra("next");\nstartActivity(next);',
        'String next = getIntent().getStringExtra("next");\nstartActivity(new Intent(this, A.class));',
    ),
    "PLATFORM_PROVIDER_PATH_TRAVERSAL": (
        "class P extends ContentProvider {\n"
        "  File f = new File(Environment.getExternalStorageDirectory(), uri.getLastPathSegment());",
        'class P extends ContentProvider {\n  File f = new File(getContext().getFilesDir(), "a.txt");',
    ),
    "PLATFORM_IMPLICIT_BROADCAST": (
        'Intent i = new Intent("com.app.CREDS");\ni.putExtra("pwd", p);\nsendBroadcast(i);',
        'Intent i = new Intent("com.app.CREDS");\ni.setPackage(getPackageName());\nsendBroadcast(i);',
    ),
    "PLATFORM_PENDING_INTENT_MUTABLE": (
        "PendingIntent pi = PendingIntent.getActivity(ctx, 0, intent, 134217728);",
        "PendingIntent pi = PendingIntent.getActivity(ctx, 0, intent, 201326592);",
    ),
    "CODE_COMMAND_EXEC": (
        "Process p = Runtime.getRuntime().exec(ip1);",
        'Process p = Runtime.getRuntime().exec("logcat -d");',
    ),
    "CODE_DYNAMIC_CODE_LOADING": (
        "DexClassLoader cl = new DexClassLoader(path, dir, null, getClassLoader());",
        "ClassLoader cl = getClassLoader();",
    ),
}


def test_every_rule_has_a_case() -> None:
    assert set(RULES) == set(CASES), set(RULES) ^ set(CASES)


@pytest.mark.parametrize("rule_id", sorted(CASES))
def test_rule_positive_and_negative(rule_id: str) -> None:
    pos, neg = CASES[rule_id]
    rule = RULES[rule_id]
    hits = match_rule_in_text(rule, pos, "Foo.java")
    assert hits, f"{rule_id} should match: {pos!r}"
    assert hits[0].line == 1 or "\n" in pos
    assert not match_rule_in_text(rule, neg, "Foo.java"), f"{rule_id} should not match: {neg!r}"


def test_secrets_are_masked() -> None:
    hits = match_rule_in_text(RULES["SECRET_AWS_KEY"], 'k = "AKIAIOSFODNN7EXAMPLE";', "A.java")
    assert hits[0].evidence == "AKIA************MPLE"
    assert "AKIAIOSFODNN7EXAMPLE" not in (hits[0].snippet or "")


def test_static_iv_field() -> None:
    src = "byte[] ivBytes = {0, 0, 0, 0};\nnew IvParameterSpec(ivBytes);"
    assert match_rule_in_text(RULES["CRYPTO_STATIC_IV"], src, "C.java")


def test_bare_http_protocol() -> None:
    assert match_rule_in_text(RULES["NET_CLEARTEXT_URL"], 'String protocol = "http://";', "D.java")


def test_log_credit_card() -> None:
    src = 'Log.e("diva-log", "Error with credit card: " + cc.getText().toString());'
    assert match_rule_in_text(RULES["STORAGE_LOG_SENSITIVE"], src, "L.java")


def _hits(rule_id: str, src: str) -> bool:
    return bool(match_rule_in_text(RULES[rule_id], src, "X.java"))


@pytest.mark.parametrize(
    "src",
    [
        "this.editor.putString(PASSWORD_KEY, loginData.password).commit();",
        "editor1.putString(ContentProviderActivity.PIN, hashPIN(pinValue));",
        'editor.putString("userPin", pin);',
        'editor.putString("superSecurePassword", p);',
    ],
)
def test_sharedprefs_sensitive_keys(src: str) -> None:
    assert _hits("STORAGE_SHAREDPREFS_SENSITIVE", src)


@pytest.mark.parametrize(
    "src",
    [
        'editor.putString("shipping_address", a);',
        'editor.putString("spinner_value", v);',
        "editor.putString(SHIPPING_KEY, a);",
        'editor.putString("email", e);',
    ],
)
def test_sharedprefs_not_sensitive_keys(src: str) -> None:
    assert not _hits("STORAGE_SHAREDPREFS_SENSITIVE", src)


def test_world_readable_numeric_mode() -> None:
    assert _hits("STORAGE_WORLD_ACCESSIBLE", 'getSharedPreferences("mySharedPreferences", 1);')
    assert _hits("STORAGE_WORLD_ACCESSIBLE", "openFileOutput(getString(R.string.f), 2)")
    assert not _hits("STORAGE_WORLD_ACCESSIBLE", 'getSharedPreferences("prefs", 0);')
    assert not _hits("STORAGE_WORLD_ACCESSIBLE", 'openFileOutput("log", 32768);')


def test_log_login_data() -> None:
    assert _hits("STORAGE_LOG_SENSITIVE", 'Log.d("ovaa", "Processing " + loginData);')
    assert not _hits("STORAGE_LOG_SENSITIVE", 'Log.d("LoginActivity", "onCreate");')


@pytest.mark.parametrize(
    "src",
    [
        "Process exec = runtime.exec(sb.toString());",
        "new ProcessBuilder(cmd).start();",
    ],
)
def test_command_exec_variable(src: str) -> None:
    assert _hits("CODE_COMMAND_EXEC", "Runtime r;\n" + src)


def test_command_exec_hardcoded_array_ignored() -> None:
    src = 'Runtime.getRuntime().exec(new String[]{"/system/xbin/which", "su"});'
    assert not _hits("CODE_COMMAND_EXEC", src)


def test_dynamic_code_package_context() -> None:
    src = "Context c = createPackageContext(packageName, 3);"
    assert _hits("CODE_DYNAMIC_CODE_LOADING", src)
    assert not _hits("CODE_DYNAMIC_CODE_LOADING", "Context c = createPackageContext(pkg, 0);")


def test_intent_redirection_intentcompat() -> None:
    src = (
        "Intent r = (Intent) IntentCompat.getParcelableExtra(getIntent(), KEY, Intent.class);\n"
        "startActivity(r);"
    )
    assert _hits("PLATFORM_INTENT_REDIRECTION", src)


def test_pending_intent_multiline_and_named_flags() -> None:
    mutable = "PendingIntent.getBroadcast(\n  ctx, 0, i,\n  PendingIntent.FLAG_UPDATE_CURRENT);"
    immutable = "PendingIntent.getBroadcast(ctx, 0, i, PendingIntent.FLAG_IMMUTABLE);"
    assert _hits("PLATFORM_PENDING_INTENT_MUTABLE", mutable)
    assert not _hits("PLATFORM_PENDING_INTENT_MUTABLE", immutable)


@pytest.mark.parametrize(
    "token",
    [
        "SK" + "0123456789abcdef" * 2,  # Twilio API key
        "123456789:AA" + "x" * 33,  # Telegram bot
        "GOCSPX-" + "y" * 28,  # Google OAuth client secret
        "glpat-" + "z" * 20,  # GitLab
        "hf_" + "Q" * 34,  # Hugging Face
        "npm_" + "n" * 36,  # npm
        "https://hooks.slack.com/services/" + "T0001/B0001/" + "abc123",
    ],
)
def test_saas_tokens(token: str) -> None:
    hits = match_rule_in_text(RULES["SECRET_SAAS_TOKEN"], f'String t = "{token}";', "T.java")
    assert hits
    assert token not in (hits[0].snippet or "")  # masked


def test_openai_rule_skips_anthropic_keys() -> None:
    src = 'String k = "sk-ant-api03-' + "A" * 90 + '";'
    assert not _hits("SECRET_OPENAI_KEY", src)
    assert _hits("SECRET_ANTHROPIC_KEY", src)


@pytest.mark.parametrize(
    "src",
    [
        'Log.e("Diva-aci1", "Couldn\'t resolve the Intent VIEW_CREDS to our activity");',
        'Log.e(TAG, "Password is empty");',
        'Log.d("GetTokenResponse", "Failed to read GetTokenResponse from JSON");',
    ],
)
def test_log_fixed_messages_not_flagged(src: str) -> None:
    assert not _hits("STORAGE_LOG_SENSITIVE", src)


def test_log_sensitive_variable() -> None:
    assert _hits("STORAGE_LOG_SENSITIVE", "Log.d(TAG, userPassword);")
    assert _hits("STORAGE_LOG_SENSITIVE", 'Log.i("auth", "token=" + session.token);')


def test_sharedprefs_library_session_key_not_flagged() -> None:
    src = 'editor.putString("com.google.android.gms.signin.internal.logSessionId", id);'
    assert not _hits("STORAGE_SHAREDPREFS_SENSITIVE", src)
