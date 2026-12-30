#!/bin/bash
# בונה את WordCraft עם הממשק העברי. LTO כבוי ושתי עבודות במקביל בלבד: במחשב 8GB זיכרון
here="$(cd "$(dirname "$0")" && pwd)"
export PATH="$HOME/.cargo/bin:$PATH"
export CRAFT_I18N_DIR="$(cygpath -m "$here/craft-i18n")" CRAFT_I18N_REQUIRED=1
export CRAFT_FONTS_DIR="$(cygpath -m "$here/craft-fonts")" CRAFT_FONTS_REQUIRED=1
export CARGO_TARGET_DIR="$(cygpath -m "$here/target")" CARGO_PROFILE_RELEASE_LTO=off CARGO_NET_GIT_FETCH_WITH_CLI=true
mkdir -p "$here/target/tmp"; export TMP="$(cygpath -w "$here/target/tmp")"; export TEMP="$TMP"
cd "$here/src" && cargo "${@:-build}" --release --locked -p wordcraft -j 2
