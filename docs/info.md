<!---
This file is used to generate your project datasheet. Please fill in the information below and delete any unused sections.
-->

## How it works

This project uses the chip's **shared SRAM**: 512 words × 32 bits with four
byte write enables, shared by every SRAM project on the chip (only one project
is active at a time, and the memory keeps its contents between selections).

The example writes single bytes, reads them back, and can run a full memory
self-test that writes and checks all 512 words with patterns that toggle every
bit in both 256-word banks.

## How to test

- Put a word address (0–63) on `ui_in[7:2]` and a byte on `uio_in`, then pulse
  `ui_in[0]`: the byte is written to the low byte of that word.
- With `ui_in[1]` low, `uo_out` shows the low byte of the addressed word.
- Raise `ui_in[1]` to start the self-test (this overwrites the memory). While
  it is high, `uo_out[0]` = done, `uo_out[1]` = pass, `uo_out[2]` = error seen.

## External hardware

None.
