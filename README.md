![](../../workflows/gds/badge.svg) ![](../../workflows/docs/badge.svg) ![](../../workflows/test/badge.svg)

# Tiny Tapeout GF180 template, with the shared SRAM

a starting point for a [Tiny Tapeout](https://tinytapeout.com/) (GF180) project that uses the chips **shared SRAM**: 512 words x 32 bits, sitting right there on the chip, if ur tile knows how to ask for it

**[use this template](https://github.com/hexa3/ttgf-sram-template/generate)** · [the shared-SRAM multiplexer](https://github.com/opilitethesmartdev/tt-multiplexer-sram-v2) · [Tiny Tapeout FAQ](https://tinytapeout.com/faq/) · [all my projects](https://sheheryar.xyz/projects)

<img src="docs/tile-pins.png" width="900" alt="All 122 signal pins of the 1x1 SRAM tile along its top edge, grouped: sram_cs, sram_we, sram_wmask, sram_addr, sram_wdata, uio_oe, uio_out, uo_out, sram_rdata, uio_in, ui_in, rst_n, clk, ena">

*the tile template. every pin sits right above the mux pin it connects to, so the 79 extra SRAM wires run straight*

## What is it?

its the standard [ttgf-verilog-template](https://github.com/TinyTapeout/ttgf-verilog-template) plus everything an SRAM project needs, for the shared-SRAM multiplexer ([tt-multiplexer-sram-v2](https://github.com/opilitethesmartdev/tt-multiplexer-sram-v2)):

- the SRAM ports on ur top module
- a 1x1 tile with the 79 SRAM pins ([`tile/`](tile/))
- a testbench model of the SRAM with the same timing as the chip ([`test/shared_sram.v`](test/shared_sram.v))
- a GDS workflow that hardens the SRAM tile and runs the tests on the gate-level netlist

the example in [`src/project.v`](src/project.v) writes and reads bytes and runs a full self-test of the memory. replace it with ur design.

## Why?

the normal Tiny Tapeout flow cant do this. `tt-gds-action` forces the standard tile template (no SRAM pins) and rejects modules with extra ports, so if u want the SRAM u have to harden the tile urself. this repo is that, already set up and passing.

```mermaid
flowchart LR
  T["ur tile<br/>(registers sram_*)"] -->|request| M["tt_mux"]
  M --> S["spine"]
  S --> R["shared SRAM<br/>512 x 32"]
  R -->|sram_rdata| S2["spine"] --> M2["tt_mux"] --> T2["back to ur tile<br/>(next cycle)"]
```

## The shared SRAM

512 words × 32 bits, four byte write enables. Add these ports to your module:

```verilog
output reg         sram_cs,     // request this cycle
output reg         sram_we,     // 1 = write, 0 = read
output reg  [3:0]  sram_wmask,  // byte enables for writes
output reg  [8:0]  sram_addr,   // word address (bit 8 picks the 256-word bank)
output reg  [31:0] sram_wdata,
input  wire [31:0] sram_rdata
```

Timing (all on ur `clk`):

- A request on `sram_*` is sampled on the rising edge of `clk`.
- Read data for a request sampled at edge *N* is on `sram_rdata` during the
  following cycle; sample it at edge *N+1*. Reads can be issued every cycle.
- A write changes only the bytes whose `sram_wmask` bit is set.
- `sram_rdata` is 0 in the cycle after a cycle without a read.

<img src="docs/sram-timing.png" width="900" alt="Timing diagram: reads of A0 and A1 on back to back cycles, each read's data available the cycle after it was sampled, then a write to A2 and zeros on sram_rdata after">

*two back-to-back reads, then a write. drawn from the rules above*

**Clock speed.** Timing analysis of the whole path (your tile → mux → spine
→ SRAM → back to your tile) at the chip's real 3.3 V supply, with this
example tile in each SRAM branch:

| Conditions | SRAM interface works up to |
|---|---|
| typical (25 °C, 3.3 V) | ~50 MHz |
| worst case (125 °C, 3.0 V, slow silicon) | ~25 MHz |

Keep `clk` at **25 MHz or below** if you want margin everywhere. These numbers
leave the SRAM macro's own access time out (it has no timing model yet): at
25 MHz the read path has about 20 ns left for it, at 50 MHz (typical) about
12 ns. Register your `sram_*` outputs (straight from flip-flops, as in the
example) and keep logic between `sram_rdata` and your flip-flops short.

The memory is shared by all SRAM projects on the chip. Only the selected
project can access it, and the contents stay when another project is selected,
so dont rely on finding ur own data again after someone else ran. (its a shared fridge. label ur stuff, and still expect it to be gone.)

## Testing

```sh
cd test
make          # RTL simulation with the SRAM model
```

[`test/shared_sram.v`](test/shared_sram.v) is the chip's SRAM front end (`rtl/tt_top.v` in the
multiplexer) around the SRAM's behavioural model, so a project that passes
here sees the same timing on silicon. It is a model: the real SRAM macro has
not been proven in silicon yet.

## Hardening

Tiny Tapeout's `tt-gds-action` **cannot** build an SRAM tile: it forces the
standard tile template (no SRAM pins) and rejects modules with extra ports.
This repo hardens with [LibreLane](https://librelane.readthedocs.io/) directly, with Tiny Tapeout's own GF180
settings:

```sh
python3 tile/gen_sram_tile.py      # SRAM tile template (already generated)
nix-shell --run "python -m librelane --manual-pdk --pdk-root \$PDK_ROOT \
    --pdk gf180mcuD src/config.json tile/sram_tile.json"
```

The GDS workflow does exactly this on every push, fails on any Magic DRC, LVS,
routing-DRC, antenna or timing error, and runs the tests on the gate-level
netlist. If you rename your module or add source files, update
`DESIGN_NAME` / `VERILOG_FILES` in `tile/sram_tile.json` as well as
`info.yaml`.

The example design hardens with 0 DRC, 0 LVS, 0 antenna violations and
positive setup/hold slack at 50 MHz.

The tile template ([`tile/gen_sram_tile.py`](tile/gen_sram_tile.py)) puts all 122 signal pins at the
positions of the mux pins they connect to ([`tile/mux_pin_x.json`](tile/mux_pin_x.json), measured
from a placed chip), so the wires between mux and tile run straight. With
pins in any other order the 79 extra wires cross in the narrow gap between
mux and tile and the chip fails global routing. The tile also buffers its
output ports (`DESIGN_REPAIR_BUFFER_OUTPUT_PORTS`), which Tiny Tapeout's
normal tiles don't, because the SRAM request has to cross the chip in one
cycle.

## Getting it onto the chip

The tile goes into the chip like any other project, with two extra settings
in the shuttle's `modules.yaml` (Tiny Tapeout's tooling does not know about
the SRAM yet):

```yaml
- name: example_sram      # your top module without "tt_um_"
  width: 1
  height: 1
  mux_id: 11              # 3, 7, 11 or 13 (the branches with SRAM)
  blk_id: 0               # 0-7, slot in that branch
  uses_sram: true
```

- **32 tiles can reach the SRAM:** blocks 0-7 of branches **3, 7, 11 and 13**
  (`TT_SRAM_MASK`). Use one of those for `mux_id`. Any other branch has no
  SRAM wires, and the tile won't connect to the memory.
- Only 1x1 tiles are provided here; larger tiles need the same pins added to
  the matching template.

## Resources

- [Tiny Tapeout FAQ](https://tinytapeout.com/faq/)
- [Shared-SRAM multiplexer and its report](https://github.com/opilitethesmartdev/tt-multiplexer-sram-v2)
- [LibreLane documentation](https://librelane.readthedocs.io/)
- [ttgf-verilog-template](https://github.com/TinyTapeout/ttgf-verilog-template), the template this one starts from
- [Khatam-V](https://github.com/hexa3/khatam-v), my game console on one Tiny Tapeout chip

## Acknowledgments

- [Tiny Tapeout](https://tinytapeout.com/) for the template, the GF180 settings and the whole idea
- <a href="https://github.com/opilitethesmartdev">opilite</a> for the [shared-SRAM multiplexer](https://github.com/opilitethesmartdev/tt-multiplexer-sram-v2)

## Contact

if u have any questions [email me](mailto:hello@sheheryar.xyz) or open an issue :)

---

[home](https://sheheryar.xyz) · [all projects](https://sheheryar.xyz/projects) · [repository](https://github.com/hexa3/ttgf-sram-template)
