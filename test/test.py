# SPDX-FileCopyrightText: © 2026 Rohan J Reddy
# SPDX-License-Identifier: Apache-2.0
"""
cocotb tests for tt_um_rohan_j_r_adaptive_adder.

The same tests run on RTL (`make`) and, through the official Tiny Tapeout
gl_test job, on the gate-level netlist (`make GATES=yes`).

Each EXECUTE result is checked bit-exactly against a Python model of the
mathematical definitions in docs/architecture.md:
  exact    : {COUT, SUM} = A + B
  fixed    : low FIXED_K sum bits = (A ^ B), the rest exact
  adaptive : low 2*level sum bits = (A ^ B), level from the LOD classifier
"""

import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles

# ----------------------------------------------------------------- constants
STB = 0x80
CMD_NOP, CMD_LOAD_A_LO, CMD_LOAD_A_HI, CMD_LOAD_B_LO, CMD_LOAD_B_HI = 0x0, 0x1, 0x2, 0x3, 0x4
CMD_EXECUTE, CMD_READ_SUM_LO, CMD_READ_SUM_HI, CMD_READ_STATUS = 0x5, 0x6, 0x7, 0x8
CMD_SET_CONFIG, CMD_READ_CONFIG = 0x9, 0xA
READ_CMDS = {CMD_READ_SUM_LO, CMD_READ_SUM_HI, CMD_READ_STATUS, CMD_READ_CONFIG}

ARCH_EXACT, ARCH_FIXED, ARCH_ADAPTIVE = 0, 1, 2
FIXED_K = 8
R = 6

SYNC_CYCLES = 5  # > 2-flop synchroniser + edge detect + register


# ----------------------------------------------------------- reference model
def ref_level(a, b, r=R):
    o = a | b
    lvl = 0
    for l, t in enumerate((r + 1, r + 4, r + 6, r + 8), start=1):
        if t < 16 and (o >> t) != 0:
            lvl = l
    return lvl


def ref_approx(a, b, k):
    """{cout, sum} with the low k sum bits replaced by A ^ B (carries exact)."""
    s = a + b
    m = (1 << k) - 1
    return (s & ~m) | ((a ^ b) & m)


def ref_model(a, b, arch, force_en=False, force_level=0):
    """Return (17-bit result, level) for the selected architecture."""
    if arch == ARCH_EXACT:
        return a + b, 0
    if arch == ARCH_FIXED:
        return ref_approx(a, b, FIXED_K), FIXED_K // 2
    lvl = min(force_level, 4) if force_en else ref_level(a, b)
    return ref_approx(a, b, 2 * lvl), lvl


# --------------------------------------------------------------- bus helpers
def u(sig):
    return sig.value.to_unsigned()


async def issue(dut, cmd, data=0):
    """Write-type command: CMD/DATA set up, STB pulse, the chip never drives."""
    assert cmd not in READ_CMDS
    dut.ui_in.value = cmd
    dut.uio_in.value = data
    await ClockCycles(dut.clk, 2)
    dut.ui_in.value = cmd | STB
    for _ in range(SYNC_CYCLES):
        await ClockCycles(dut.clk, 1)
        assert u(dut.uio_oe) == 0x00, f"chip drove uio during cmd {cmd:#x}"
    dut.ui_in.value = cmd
    await ClockCycles(dut.clk, SYNC_CYCLES)
    assert u(dut.uio_oe) == 0x00


async def read(dut, cmd):
    """Read-type command: host releases uio, chip drives while STB is high."""
    assert cmd in READ_CMDS
    dut.uio_in.value = 0
    dut.ui_in.value = cmd
    await ClockCycles(dut.clk, 2)
    assert u(dut.uio_oe) == 0x00
    dut.ui_in.value = cmd | STB
    await ClockCycles(dut.clk, SYNC_CYCLES)
    assert u(dut.uio_oe) == 0xFF, "chip not driving during read"
    assert (u(dut.uo_out) >> 7) & 1 == 1, "DRIVING flag not set"
    val = u(dut.uio_out)
    dut.ui_in.value = cmd
    await ClockCycles(dut.clk, SYNC_CYCLES)
    assert u(dut.uio_oe) == 0x00, "chip did not release uio"
    return val


async def load(dut, a, b):
    await issue(dut, CMD_LOAD_A_LO, a & 0xFF)
    await issue(dut, CMD_LOAD_A_HI, a >> 8)
    await issue(dut, CMD_LOAD_B_LO, b & 0xFF)
    await issue(dut, CMD_LOAD_B_HI, b >> 8)


async def set_config(dut, arch, force_en=False, force_level=0):
    await issue(dut, CMD_SET_CONFIG, (force_level << 5) | (int(force_en) << 4) | arch)


async def add_and_check(dut, a, b, arch, force_en=False, force_level=0):
    await load(dut, a, b)
    assert (u(dut.uo_out) >> 4) & 1 == 0, "VALID not cleared by LOAD"
    await issue(dut, CMD_EXECUTE)
    exp, exp_lvl = ref_model(a, b, arch, force_en, force_level)

    uo = u(dut.uo_out)
    assert uo & 0x7 == exp_lvl, f"A={a} B={b} arch={arch}: level {uo & 7} != {exp_lvl}"
    assert (uo >> 3) & 1 == exp >> 16, f"A={a} B={b} arch={arch}: COUT mismatch"
    assert (uo >> 4) & 1 == 1, "VALID not set after EXECUTE"
    assert (uo >> 5) & 3 == arch

    lo = await read(dut, CMD_READ_SUM_LO)
    hi = await read(dut, CMD_READ_SUM_HI)
    st = await read(dut, CMD_READ_STATUS)
    got = (hi << 8) | lo
    assert got == exp & 0xFFFF, (
        f"A={a:#06x} B={b:#06x} arch={arch} force={force_en}/{force_level}: "
        f"SUM {got:#06x} != {exp & 0xFFFF:#06x}")
    exp_st = (1 << 7) | (1 << 6) | (arch << 4) | ((exp >> 16) << 3) | exp_lvl
    assert st == exp_st, f"STATUS {st:#04x} != {exp_st:#04x}"


async def start(dut):
    clock = Clock(dut.clk, 10, unit="us")
    cocotb.start_soon(clock.start())
    await reset(dut)


async def reset(dut):
    dut.ena.value = 1
    dut.ui_in.value = 0
    dut.uio_in.value = 0
    dut.rst_n.value = 0
    await ClockCycles(dut.clk, 10)
    dut.rst_n.value = 1
    await ClockCycles(dut.clk, 2)


# ---------------------------------------------------------------------- tests
DIRECTED = [
    (0, 0), (65535, 1), (1, 65535), (65535, 65535), (0x7FFF, 0x0001),
    (0x00FF, 0x0001), (0x0001, 0x00FF), (0x00FF, 0x00FF),  # worst-case +/-254 at L4
    (0x5555, 0xAAAA), (0xAAAA, 0x5555), (0xAAAA, 0xAAAA), (0x5555, 0x5555),
    (1, 1), (2, 3),
    # minimum and maximum of every magnitude class (on max(A,B) = msb of A|B)
    (127, 127), (128, 0), (128, 127), (1023, 1023), (1024, 0), (1024, 1023),
    (4095, 4095), (4096, 0), (4096, 4095), (16383, 16383), (16384, 0), (16384, 255),
    (0x8000, 0x8000),
]


@cocotb.test()
async def test_reset_state(dut):
    """Reset clears state: adaptive arch, no valid result, bus released."""
    await start(dut)
    assert u(dut.uio_oe) == 0x00
    assert u(dut.uo_out) == (ARCH_ADAPTIVE << 5), f"uo_out={u(dut.uo_out):#04x}"
    assert await read(dut, CMD_READ_CONFIG) == ARCH_ADAPTIVE
    assert await read(dut, CMD_READ_STATUS) == 0x60  # DRIVING=1, ARCH=2
    assert await read(dut, CMD_READ_SUM_LO) == 0
    assert await read(dut, CMD_READ_SUM_HI) == 0

    # Reset in the middle of use clears everything again.
    await set_config(dut, ARCH_FIXED, True, 3)
    await add_and_check(dut, 0x1234, 0x0F0F, ARCH_FIXED, True, 3)
    dut.rst_n.value = 0
    await ClockCycles(dut.clk, 3)
    assert u(dut.uio_oe) == 0x00
    dut.rst_n.value = 1
    await ClockCycles(dut.clk, 2)
    assert u(dut.uo_out) == (ARCH_ADAPTIVE << 5)
    assert await read(dut, CMD_READ_CONFIG) == ARCH_ADAPTIVE
    assert await read(dut, CMD_READ_SUM_LO) == 0


@cocotb.test()
async def test_directed(dut):
    """Directed corner cases on all three architectures."""
    await start(dut)
    for arch in (ARCH_EXACT, ARCH_FIXED, ARCH_ADAPTIVE):
        await set_config(dut, arch)
        for a, b in DIRECTED:
            await add_and_check(dut, a, b, arch)


@cocotb.test()
async def test_random(dut):
    """Random operands with log-uniform magnitudes so every class is hit."""
    await start(dut)
    rng = random.Random(0xADD)

    def operand():
        return rng.getrandbits(rng.randint(1, 16))

    for arch in (ARCH_EXACT, ARCH_FIXED, ARCH_ADAPTIVE):
        await set_config(dut, arch)
        for _ in range(40):
            await add_and_check(dut, operand(), operand(), arch)


@cocotb.test()
async def test_force_level(dut):
    """Force-level override, including clamping of levels 5..7 to 4."""
    await start(dut)
    for lvl in range(8):
        await set_config(dut, ARCH_ADAPTIVE, True, lvl)
        cfg = await read(dut, CMD_READ_CONFIG)
        assert cfg == (min(lvl, 4) << 5) | (1 << 4) | ARCH_ADAPTIVE, f"config {cfg:#04x}"
        for a, b in ((0x00FF, 0x00FF), (0x0001, 0x00FF), (0x1234, 0x5678)):
            await add_and_check(dut, a, b, ARCH_ADAPTIVE, True, lvl)


@cocotb.test()
async def test_ena_gating(dut):
    """With ena low the chip ignores strobes and never drives uio."""
    await start(dut)
    await load(dut, 0x0102, 0x0304)
    await issue(dut, CMD_EXECUTE)
    dut.ena.value = 0
    dut.ui_in.value = CMD_LOAD_A_LO
    dut.uio_in.value = 0xEE
    await ClockCycles(dut.clk, 2)
    dut.ui_in.value = CMD_LOAD_A_LO | STB
    await ClockCycles(dut.clk, SYNC_CYCLES)
    dut.ui_in.value = CMD_READ_SUM_LO | STB
    await ClockCycles(dut.clk, SYNC_CYCLES)
    assert u(dut.uio_oe) == 0x00, "chip drove uio while ena=0"
    dut.ui_in.value = 0
    await ClockCycles(dut.clk, SYNC_CYCLES)
    dut.ena.value = 1
    await ClockCycles(dut.clk, 2)
    # Result and VALID untouched: the LOAD with ena=0 was ignored.
    assert (u(dut.uo_out) >> 4) & 1 == 1
    exp, _ = ref_model(0x0102, 0x0304, ARCH_ADAPTIVE)
    assert await read(dut, CMD_READ_SUM_LO) == exp & 0xFF


@cocotb.test()
async def test_all_opcodes_bus_direction(dut):
    """uio_oe for every one of the 16 opcodes; reserved opcodes change nothing."""
    await start(dut)
    await set_config(dut, ARCH_FIXED)
    await add_and_check(dut, 0x1357, 0x2468, ARCH_FIXED)
    before = (u(dut.uo_out), await read(dut, CMD_READ_SUM_LO), await read(dut, CMD_READ_SUM_HI),
              await read(dut, CMD_READ_CONFIG))
    for op in range(16):
        dut.uio_in.value = 0
        dut.ui_in.value = op
        await ClockCycles(dut.clk, 2)
        dut.ui_in.value = op | STB
        await ClockCycles(dut.clk, SYNC_CYCLES)
        exp_oe = 0xFF if op in READ_CMDS else 0x00
        assert u(dut.uio_oe) == exp_oe, f"opcode {op:#x}: uio_oe={u(dut.uio_oe):#04x}"
        dut.ui_in.value = op
        await ClockCycles(dut.clk, SYNC_CYCLES)
        assert u(dut.uio_oe) == 0x00
    # Reserved opcodes 0xB..0xF (and NOP) must not have changed any state.
    # (0x1-0x5, 0x9 above ran with DATA = 0, so re-establish and compare only
    # after a clean sequence that skips them.)
    await reset(dut)
    await set_config(dut, ARCH_FIXED)
    await add_and_check(dut, 0x1357, 0x2468, ARCH_FIXED)
    for op in [CMD_NOP] + list(range(0xB, 0x10)):
        await issue(dut, op, 0xA5)
    after = (u(dut.uo_out), await read(dut, CMD_READ_SUM_LO), await read(dut, CMD_READ_SUM_HI),
             await read(dut, CMD_READ_CONFIG))
    assert after == before, f"reserved opcode changed state: {before} -> {after}"


@cocotb.test()
async def test_arch3_and_strobe_hold(dut):
    """ARCH=3 (reserved) behaves as adaptive; a long STB executes only once."""
    await start(dut)
    await issue(dut, CMD_SET_CONFIG, 0x03)
    assert await read(dut, CMD_READ_CONFIG) == 0x03
    await load(dut, 0x0001, 0x00FF)
    await issue(dut, CMD_EXECUTE)
    exp, lvl = ref_model(0x0001, 0x00FF, ARCH_ADAPTIVE)
    assert u(dut.uo_out) & 0x7 == lvl
    lo = await read(dut, CMD_READ_SUM_LO)
    hi = await read(dut, CMD_READ_SUM_HI)
    assert (hi << 8) | lo == exp & 0xFFFF

    # Hold STB high for many cycles while DATA changes: only the value present
    # at the synchronised rising edge may be captured.
    dut.ui_in.value = CMD_LOAD_A_LO
    dut.uio_in.value = 0x11
    await ClockCycles(dut.clk, 2)
    dut.ui_in.value = CMD_LOAD_A_LO | STB
    await ClockCycles(dut.clk, SYNC_CYCLES)
    dut.uio_in.value = 0x99           # protocol violation: data changes during STB
    await ClockCycles(dut.clk, 20)
    dut.ui_in.value = CMD_LOAD_A_LO
    await ClockCycles(dut.clk, SYNC_CYCLES)
    await issue(dut, CMD_LOAD_A_HI, 0x00)
    await issue(dut, CMD_LOAD_B_LO, 0x00)
    await issue(dut, CMD_LOAD_B_HI, 0x00)
    await issue(dut, CMD_SET_CONFIG, ARCH_EXACT)
    await issue(dut, CMD_EXECUTE)
    assert await read(dut, CMD_READ_SUM_LO) == 0x11, "LOAD executed more than once per strobe"
