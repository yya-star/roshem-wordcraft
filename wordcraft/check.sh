#!/bin/bash
# בדיקות של חבילה אחת, בלי לבנות את התוכנה: check.sh test|check <חבילה> [מסנן]
here="$(cd "$(dirname "$0")" && pwd)"
export PATH="$HOME/.cargo/bin:$PATH" CRAFT_I18N_DIR="$(cygpath -m "$here/craft-i18n")" CRAFT_FONTS_DIR="$(cygpath -m "$here/craft-fonts")"
export CARGO_TARGET_DIR="$(cygpath -m "$here/target")" CARGO_PROFILE_RELEASE_LTO=off CARGO_NET_GIT_FETCH_WITH_CLI=true
export TMP="$(cygpath -w "$here/target/tmp")"; export TEMP="$TMP"
cd "$here/src" && nice -n 19 cargo "$1" --release --locked -p "$2" --lib -j ${JOBS:-1} ${3:+-- "${@:3}"}
