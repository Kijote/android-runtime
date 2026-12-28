#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
source ./runtime-env.sh
cache="${XDG_CACHE_HOME:-$HOME/.cache}/android-runtime"
mkdir -p "$cache"
exec 9>"$cache/build.lock"
flock 9
if [[ ! -x "$cache/gradle-8.9/bin/gradle" ]]; then
  tmp=$(mktemp -d "$cache/build.XXXXXX")
  trap 'rm -rf "$tmp"' EXIT
  curl --fail --location --retry 2 --proto '=https' --proto-redir '=https' \
    https://services.gradle.org/distributions/gradle-8.9-bin.zip -o "$tmp/gradle.zip"
  echo "d725d707bfabd4dfdc958c624003b3c80accc03f7037b5122c4b1d0ef15cecab  $tmp/gradle.zip" | sha256sum -c -
  unzip -q "$tmp/gradle.zip" -d "$tmp"
  mv "$tmp/gradle-8.9" "$cache/"
fi
if [[ ! -f "$ANDROID_HOME/platforms/android-35/android.jar" ]]; then
  sdkmanager "platforms;android-35"
fi
"$cache/gradle-8.9/bin/gradle" -p probe :app:assembleDebug
