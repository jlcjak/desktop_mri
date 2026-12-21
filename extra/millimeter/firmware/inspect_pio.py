"""Instruction and stream audit of the actual pioasm output, in clock ticks.
No pad, silicon, bus-contention or analog simulations. No hardware connection.
"""

import re
import sys
from pathlib import Path
from native import Shot, compile_plan


def instructions(header, name):
    text = header.split(name + "_program_instructions[] = {")[1].split("};")[0]
    op = [int(v, 16) for v in re.findall(r"0x[0-9a-f]{4}", text)]
    assert "#define " + name + "_wrap_target 0\n" in header
    assert (
        "#define " + name + "_wrap " + str(10 if name == "converter" else len(op) - 1) + "\n"
        in header
    )
    return op


def converter(op, s, p):
    assert op == [
        0x92A0,
        0xA227,
        0x122B,
        0x82A0,
        0xB247,
        0xA242,
        0xB242,
        0x0246,
        0xB142,
        0x5008,
        0x0288,
        0x000B,
    ]
    # Execute every instruction. Sideset occurs on the instruction clock.
    words = iter(p.window[: p.window_words])
    t = pc = x = y = osr = count = 0
    size = (s.pre + s.post) * 22
    while pc != 11:
        ins = op[pc]
        nextpc = (pc + 1) % 11
        duration = 1 + ((ins >> 8) & 15)
        assert t < 6 * 22 * (p.duration_us + 2)
        assert int(t % 6 < 3) == (ins >> 12) & 1 and (t + duration - 1) // 3 == t // 3
        if pc in (0, 3):
            osr = next(words)
        elif pc == 1:
            x = osr
        elif pc == 2:
            if x == 0:
                nextpc = ins & 31
        elif pc == 4:
            y = osr
        elif pc == 7:
            if x:
                nextpc = ins & 31
            x -= 1
        elif pc == 9:
            i = min(count // size, s.echoes - 1)
            offset = count - i * size
            expected = (p.centre_us + 1400 * i - s.pre) * 22 + offset
            assert t == 6 * expected + 8, (t, expected)
            count += 1
        elif pc == 10:
            if y:
                nextpc = ins & 31
            y -= 1
        t += duration
        pc = nextpc
    assert next(words, None) is None and count == 4 * p.rx_words
    assert t == 6 * (p.first_sample + 30800 * (s.echoes - 1) + count - (s.echoes - 1) * size) + 15
    return count, t


def controller(op, p):
    assert op == [0x8080] + [0x6A03] * 9 + [0x6903]
    t = i = 0
    states = []
    for word in (*p.gate[: p.gate_words], None, None):
        for ins in op:
            if ins == 0x8080:
                osr = word or 0
            else:
                assert t == 12 + 132 * i
                states.append(osr & 7)
                osr >>= 3
                i += 1
            t += 12 * (1 + ((ins >> 8) & 31))
    assert not any(states[-20:]) and 0 not in (p.gate_words, p.window_words)
    return states


def carrier(op, s, p, gates):
    assert op == [0x6001, 0x602F, 0x0042]
    pulls = iter(p.tx[: p.rf_words])
    osr = next(pulls)
    shifted = t = high = 0
    # A shift reaching 32 pulls in parallel with OUT, not an extra tick.
    # Run-length jump executes X+1 times, including the terminal jump.
    for i in range(2 * p.rf_words):
        pin = osr & 1
        osr >>= 1
        shifted += 1
        x = osr & 32767
        osr >>= 15
        shifted += 15
        if shifted == 32:
            osr = next(pulls, None)
            shifted = 0
        if pin:
            assert gates[(t - 12) // 132] & 1 and gates[(t + x + 2 - 12) // 132] & 1
            high += x + 3
        t += x + 3
    assert osr is None and not pin and t >= (p.duration_us + 700) * 132
    assert bool(high) == bool(s.mode)
    return high, t


def audit(path):
    header = Path(path).read_text()
    adc, rf, gates = [instructions(header, n) for n in ("converter", "carrier", "gates")]
    assert sum(map(len, (adc, rf, gates))) <= 32
    src = Path(__file__).with_name("main.c").read_text()
    for required in (
        "sm_config_set_clkdiv_int_frac8(&config[SM_GATE],12,0)",
        "sm_config_set_out_shift(&config[SM_RF],true,true,32)",
        "sm_config_set_in_shift(&config[SM_ADC],true,true,32)",
        "pio_enable_sm_mask_in_sync(BUS,SMASK)",
        "pio_sm_exec(BUS,SM_RF,pio_encode_pull(false,true))",
        "pio_sm_exec(BUS,SM_GATE,pio_encode_set(pio_x,0))",
    ):
        assert required in src
    cases = [
        (0, 1536509, 41, 650, 0, 0, 0, 0, 17, 1),
        (1, 1234567, 89, 651, 0, 0, 1, 192, 16, 1),
        (2, 1800000, 90, 1950, 0, 0, 2, 192, 599, 1),
        (3, 2000000, 89, 2600, 2180, -2180, 3, 600, 600, 1),
    ]
    cases += [
        (4, f, w, d, d - 420, 420 - d, q, 140, 140, n)
        for f, w, d, q, n in [
            (1100000, 20, 1500, 0, 1),
            (1800000, 35, 3000, 2, 4),
            (1536509, 41, 3300, 0, 8),
            (1539559, 41, 3700, 0, 16),
            (1536509, 41, 3700, 2, 24),
            (2000000, 60, 4000, 0, 24),
        ]
    ]
    reads = 0
    for args in cases:
        s = Shot(*args)
        p = compile_plan(s)
        states = controller(gates, p)
        n, t1 = converter(adc, s, p)
        high, t2 = carrier(rf, s, p, states)
        reads += n
        assert t1 < t2
    for ns in (4.4, 8.5, 12, 16, 20, 24, 28):
        # Four synchronizer/mapping clocks assumed. Confirm on a scope.
        assert (4000 / 132 - ns) // (6000 / 132) == 0
    print(
        f"{len(cases)} PIO traces, {reads} received bytes. Continuous 22 MHz, read at +8 ticks, 1 us gates, zero tail."
    )


if __name__ == "__main__":
    audit(sys.argv[1])
