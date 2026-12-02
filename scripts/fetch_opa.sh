#!/bin/bash
# Download the pinned OPA release into .tools/opa (a static build from the OPA GitHub releases). The Linux
# x86-64 build is checked against its SHA-256. Trace finds OPA as $OPA_BIN, else .tools/opa, else `opa` on PATH.
#
#   scripts/fetch_opa.sh
set -euo pipefail
cd "$(dirname "$0")/.."
VERSION=1.22.4
SHA256_LINUX_AMD64=35e3b352e715e80624ead6c89930d8585f6f7d94cdc409eb2a9fe36620dcccba
case "$(uname -s)-$(uname -m)" in
  Linux-x86_64) arch=linux_amd64 ;;
  Linux-aarch64) arch=linux_arm64 ;;
  Darwin-arm64) arch=darwin_arm64 ;;
  Darwin-x86_64) arch=darwin_amd64 ;;
  *) echo "unsupported platform $(uname -s)-$(uname -m)" >&2; exit 1 ;;
esac
mkdir -p .tools
out=.tools/opa-$VERSION
if [ ! -x "$out" ]; then
  curl -fsSL -o "$out" "https://github.com/open-policy-agent/opa/releases/download/v$VERSION/opa_${arch}_static"
  if [ "$arch" = linux_amd64 ]; then
    echo "$SHA256_LINUX_AMD64  $out" | sha256sum -c - >/dev/null || { echo "checksum mismatch for $out" >&2; rm -f "$out"; exit 1; }
  fi
  chmod +x "$out"
fi
ln -sfn "opa-$VERSION" .tools/opa
.tools/opa version | head -1
