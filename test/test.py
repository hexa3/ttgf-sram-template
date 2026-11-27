# SPDX-FileCopyrightText: © 2024 Tiny Tapeout
# SPDX-License-Identifier: Apache-2.0

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles


async def reset(dut):
    clock = Clock(dut.clk, 10, unit="us")
    cocotb.start_soon(clock.start())
    dut.ena.value = 1
    dut.ui_in.value = 0
    dut.uio_in.value = 0
    dut.rst_n.value = 0
    await ClockCycles(dut.clk, 10)
    dut.rst_n.value = 1
    await ClockCycles(dut.clk, 2)


async def write_byte(dut, word, value):
    """Write `value` into the low byte of `word` (0..63) via ui_in[0]."""
    dut.uio_in.value = value
    dut.ui_in.value = (word << 2)
    await ClockCycles(dut.clk, 3)
    dut.ui_in.value = (word << 2) | 0b01  # rising edge on ui_in[0]
    await ClockCycles(dut.clk, 3)
    dut.ui_in.value = (word << 2)
    await ClockCycles(dut.clk, 3)


async def read_byte(dut, word):
    dut.ui_in.value = (word << 2)
    await ClockCycles(dut.clk, 5)
    return int(dut.uo_out.value)


@cocotb.test()
async def test_write_read(dut):
    """Bytes written through the shared SRAM read back correctly."""
    await reset(dut)
    values = {0: 0x00, 1: 0xA5, 5: 0x3C, 17: 0xFF, 42: 0x5A, 63: 0x81}
    for word, value in values.items():
        await write_byte(dut, word, value)
    for word, value in values.items():
        got = await read_byte(dut, word)
        assert got == value, f"word {word}: read {got:#04x}, wrote {value:#04x}"


@cocotb.test()
async def test_overwrite(dut):
    """A second write replaces the first, and leaves other words alone."""
    await reset(dut)
    await write_byte(dut, 7, 0x11)
    await write_byte(dut, 8, 0x22)
    await write_byte(dut, 7, 0x99)
    assert await read_byte(dut, 7) == 0x99
    assert await read_byte(dut, 8) == 0x22


@cocotb.test()
async def test_self_test(dut):
    """The full 512 x 32-bit self-test passes."""
    await reset(dut)
    dut.ui_in.value = 0b10  # rising edge on ui_in[1], and show status
    for _ in range(4000):
        await ClockCycles(dut.clk, 1)
        if int(dut.uo_out.value) & 1:
            break
    status = int(dut.uo_out.value)
    assert status & 1, "self-test did not finish"
    assert status & 0b100 == 0, "self-test saw a read-back error"
    assert status & 0b010, "self-test did not pass"
