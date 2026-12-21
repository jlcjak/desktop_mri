#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
: "${PICO_SDK_PATH:?Set PICO_SDK_PATH to Pico SDK 2.2.0 with TinyUSB installed}"
out="${1:-build}"
mkdir -p "$out" ../console
cc -std=c11 -O2 -Wall -Wextra -Werror -pedantic sequence.c test_sequence.c -lm -o "$out/test_sequence"
"$out/test_sequence"
cmake -S . -B "$out" -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build "$out" --parallel 8
arm-none-eabi-size "$out/leaf.elf"
python3 verify_pio.py "$out/scan.pio.h"
python3 uf2.py "$out/leaf.bin" ../console/leaf.uf2

