#!/bin/sh
# OpenHack (https://github.com/openhackai/OpenHack), always the same version and without its telemetry:
#   sh .agents/skills/security-scan/openhack.sh scan src --claude-code     or any other command of OpenHack
# The first time, it downloads it and compares it with the SHA-256 written here. To change the version, check
# before the signature (.sig) of the four archives with the key in src/core/updates.ts of OpenHack.
set -eu
VERSION=2.1.1
export OPENHACK_TELEMETRY=0 OPENHACK_NO_UPDATE_CHECK=1

fail() {
  echo "[FAIL] $1" >&2
  echo "What to do: $2" >&2
  exit 1
}

case "$(uname -s)-$(uname -m)" in
  Linux-x86_64) platform=linux-x64 sha=60e9cf0d17320bd4399d76cda72892f8280a3a2a9a79a8c5fb0e4154c54302c9 ;;
  Linux-aarch64 | Linux-arm64) platform=linux-arm64 sha=fddd13c6f4db16409281884ecca8b8dbf8ab74af60e32764e8b62f6b6c2057e0 ;;
  Darwin-x86_64) platform=darwin-x64 sha=abdb6bf410ab0a85204f67e8b0c6d92366464e1e7edb94811f11ac9dea3e1276 ;;
  Darwin-arm64) platform=darwin-arm64 sha=edc6909b27898e5d89f76bf96f55bb7d8fee3f795881ee5d92f47c9ac8b7663a ;;
  *) fail "OpenHack has no version for this system." "use Linux or macOS. In Windows, WSL." ;;
esac
[ "${1:-}" != update ] || fail "This OpenHack does not update by itself." "change VERSION and the four sums in $0, after checking the signatures."

cache="${XDG_CACHE_HOME:-$HOME/.cache}/project-harness"
name="openhack-$VERSION-$platform"
if [ ! -x "$cache/$name/openhack" ]; then
  mkdir -p "$cache"
  work=$(mktemp -d "$cache/download.XXXXXX")
  trap 'rm -rf "$work"' EXIT
  trap 'exit 130' INT TERM
  echo "Downloading OpenHack $VERSION (about 50 MB, only this time)" >&2
  curl --proto '=https' --proto-redir '=https' -fsSL -o "$work/archive" \
    "https://github.com/openhackai/OpenHack/releases/download/v$VERSION/$name.tar.gz" ||
    fail "OpenHack $VERSION could not be downloaded." "check the connection and run it again."
  if command -v sha256sum >/dev/null 2>&1; then found=$(sha256sum <"$work/archive"); else found=$(shasum -a 256 <"$work/archive"); fi
  [ "${found%% *}" = "$sha" ] ||
    fail "The download is not the file that was checked. It has not run, and it is deleted." "do not change the sum to make it pass: look at https://github.com/openhackai/OpenHack/releases first."
  tar -xzf "$work/archive" -C "$work"
  rm -rf "${cache:?}/$name"
  mv "$work/$name" "$cache/$name"
  rm -rf "$work"
  trap - EXIT INT TERM
fi
exec "$cache/$name/openhack" "$@"
