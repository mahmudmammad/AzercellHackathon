#!/usr/bin/env bash
# Download intentionally vulnerable demo apps into samples/.
set -euo pipefail
cd "$(dirname "$0")/../samples"

fetch() {
  local name="$1" url="$2"
  if [[ -f "$name" ]]; then echo "✓ $name already present"; return; fi
  echo "↓ $name"
  curl -fL --retry 3 -o "$name.part" "$url" && mv "$name.part" "$name"
}

fetch InsecureBankv2.apk "https://github.com/dineshshetty/Android-InsecureBankv2/raw/master/InsecureBankv2.apk"
fetch DIVA.apk "https://github.com/0xArab/diva-apk-file/raw/main/DivaApplication.apk"
# Benchmark apps (see backend/benchmark/expected.yaml)
fetch OVAA.apk "https://github.com/oversecured/ovaa/releases/download/1.0.0/app-debug.apk"
fetch AndroGoat.apk "https://github.com/satishpatnayak/AndroGoat/releases/download/v2.0.1/AndroGoat.apk"
fetch InjuredAndroid.apk "https://github.com/B3nac/InjuredAndroid/releases/download/v1.0.12/InjuredAndroid-1.0.12-release.apk"
ls -lh ./*.apk
