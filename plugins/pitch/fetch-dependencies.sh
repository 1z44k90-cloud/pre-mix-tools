#!/usr/bin/env bash
set -euo pipefail

dependency_dir="${1:?Usage: bash fetch-dependencies.sh /absolute/path/to/dependencies}"
case "$dependency_dir" in
  /*) ;;
  *) printf 'Dependency directory must be absolute.\n' >&2; exit 1 ;;
esac

checkout_revision() {
  local directory="$1" url="$2" revision="$3"
  mkdir -p "$directory"
  git -C "$directory" init --quiet
  git -C "$directory" -c protocol.file.allow=never fetch --depth 1 "$url" "$revision"
  git -C "$directory" checkout --detach "$revision"
  test "$(git -C "$directory" rev-parse HEAD)" = "$revision"
}

iplug_dir="$dependency_dir/iPlug2"
vst3_dir="$iplug_dir/Dependencies/IPlug/VST3_SDK"

checkout_revision "$iplug_dir" https://github.com/iPlug2/iPlug2.git bae0ef8dae862d181e19abfbe38fcab24e36db8e
# iPlug2 ships a tracked placeholder where the real SDK checkout belongs.
if [[ ! -d "$vst3_dir/.git" && -f "$vst3_dir/README.md" ]]; then
  git -C "$iplug_dir" diff --quiet HEAD -- Dependencies/IPlug/VST3_SDK/README.md
  mv "$vst3_dir/README.md" "$dependency_dir/iPlug2-VST3-placeholder.md"
fi
checkout_revision "$vst3_dir" https://github.com/steinbergmedia/vst3sdk.git 3cdf9ca5d1f5b1b21e0a86832aa4abe55607bd96

# Relative Git submodule URLs, if used upstream, resolve against this origin.
git -C "$vst3_dir" config remote.origin.url https://github.com/steinbergmedia/vst3sdk.git
git -C "$vst3_dir" -c protocol.file.allow=never submodule update --init --depth 1 --jobs 4 -- base cmake pluginterfaces public.sdk
