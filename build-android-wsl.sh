#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [[ -d /usr/lib/jvm/java-17-openjdk-amd64 ]]; then
  export JAVA_HOME=/usr/lib/jvm/java-17-openjdk-amd64
  export PATH="$JAVA_HOME/bin:$PATH"
fi

if ! command -v java >/dev/null 2>&1; then
  echo "Java غير موجود. شغّل setup-android-wsl.sh أولاً." >&2
  exit 1
fi

VENV_DIR=".buildozer-venv"
if [[ ! -x "$VENV_DIR/bin/buildozer" ]]; then
  python3 -m venv "$VENV_DIR"
  "$VENV_DIR/bin/python" -m pip install --upgrade pip setuptools wheel
  "$VENV_DIR/bin/python" -m pip install buildozer 'Cython==0.29.36'
fi

"$VENV_DIR/bin/buildozer" android debug

APK_PATH="$(find bin -maxdepth 1 -type f -name '*.apk' -print -quit)"
if [[ -z "$APK_PATH" ]]; then
  echo "انتهى البناء دون العثور على ملف APK داخل bin/." >&2
  exit 2
fi
printf '\nتم إنشاء APK: %s\n' "$APK_PATH"
