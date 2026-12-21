#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
: "${PICO_SDK_PATH:?Set PICO_SDK_PATH to Pico SDK 2.2.0 with TinyUSB installed}"
export SOURCE_DATE_EPOCH="${SOURCE_DATE_EPOCH:-1797724800}"
out="${1:-build}"
mkdir -p "$out" ../host
cc -std=c11 -O2 -Wall -Wextra -Werror -pedantic sequence.c test_sequence.c -lm -o "$out/test_sequence"
"$out/test_sequence"
cmake -S . -B "$out" -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build "$out" --parallel 8
arm-none-eabi-size "$out/millimeter.elf"
python3 inspect_pio.py "$out/scan.pio.h"
python3 ../../firmware/uf2.py "$out/millimeter.bin" ../host/millimeter.uf2
