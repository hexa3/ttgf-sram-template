#!/usr/bin/env python3
"""Make the 1x1 SRAM tile template from Tiny Tapeout's GF180 1x1 tile.

An SRAM tile has the 43 standard signal pins plus the 79 shared-SRAM signals
(tt-multiplexer ol2/tt_top/tt_um_sram_tpl.v):

  outputs: sram_cs, sram_we, sram_wmask[3:0], sram_addr[8:0], sram_wdata[31:0]
  inputs:  sram_rdata[31:0]

The multiplexer connects a tile to its mux with straight vertical wires from
each mux pin to the tile edge, and the router finishes the connection along
the edge. With 122 pins in the narrow gap between mux and tile, the pins must
be in the same order as the mux pins or the wires cross and the gap
congests. So every pin (standard and SRAM) is placed at the x of the mux pin
it connects to (tile/mux_pin_x.json, measured from a placed chip).

left_half_shift_um in that table is how far left-half tiles (mirrored muxes)
see the pattern shifted; pins sit halfway between the two halves. In the
wafer.space pad-ring layout both halves line up (shift 0), so every pin sits
straight under its mux pin, on a Metal4 track, with no jog.

Pins keep Tiny Tapeout's layer, size and edge (Metal4, top edge).

Usage: python3 tile/gen_sram_tile.py  (writes tile/tt_block_1x1_pgvdd_sram.def)
SPDX-License-Identifier: Apache-2.0
"""
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, 'tt_block_1x1_pgvdd.def')
DST = os.path.join(HERE, 'tt_block_1x1_pgvdd_sram.def')
MUX = os.path.join(HERE, 'mux_pin_x.json')

SRAM_PINS = (
	[('sram_cs', 'OUTPUT'), ('sram_we', 'OUTPUT')]
	+ [(f'sram_wmask[{i}]', 'OUTPUT') for i in range(4)]
	+ [(f'sram_addr[{i}]', 'OUTPUT') for i in range(9)]
	+ [(f'sram_wdata[{i}]', 'OUTPUT') for i in range(32)]
	+ [(f'sram_rdata[{i}]', 'INPUT') for i in range(32)]
)

PIN_RE = re.compile(
	r'    - (\S+) \+ NET (\S+) \+ DIRECTION (\S+) \+ USE SIGNAL\n'
	r'      \+ PORT\n'
	r'        \+ LAYER (\S+) \( (-?\d+) (-?\d+) \) \( (-?\d+) (-?\d+) \)\n'
	r'        \+ PLACED \( (-?\d+) (-?\d+) \) (\S+) ;\n')


def main():
	d = open(SRC).read()
	mux = json.load(open(MUX))
	xs_um = mux['pins']
	shift = mux['left_half_shift_um'] / 2
	dbu = int(re.search(r'UNITS DISTANCE MICRONS (\d+)', d).group(1))

	std = PIN_RE.findall(d)
	if len(std) != 43:
		raise SystemExit(f'expected 43 standard pins, found {len(std)}')
	layer, lx0, ly0, lx1, ly1 = std[0][3:8]
	y, orient = std[0][9], std[0][10]

	pins = [(p[0], p[2]) for p in std] + SRAM_PINS
	missing = [n for n, _ in pins if n not in xs_um]
	if missing or len(xs_um) != len(pins):
		raise SystemExit(f'mux pin table does not match the tile pins: {missing}')

	def x_of(name):
		return int(round((xs_um[name] + shift) * dbu / 10)) * 10

	text = []
	for name, direction in sorted(pins, key=lambda p: x_of(p[0])):
		text.append(
			f'    - {name} + NET {name} + DIRECTION {direction} + USE SIGNAL\n'
			f'      + PORT\n'
			f'        + LAYER {layer} ( {lx0} {ly0} ) ( {lx1} {ly1} )\n'
			f'        + PLACED ( {x_of(name)} {y} ) {orient} ;\n')

	# Replace the standard signal pins, keep the power pins.
	start = d.index(PIN_RE.search(d).group(0))
	end = PIN_RE.search(d, start)
	for m in PIN_RE.finditer(d):
		end = m.end()
	d = d[:start] + ''.join(text) + d[end:]

	n_pins = int(re.search(r'\nPINS (\d+) ;', d).group(1))
	d = d.replace(f'\nPINS {n_pins} ;', f'\nPINS {n_pins + len(SRAM_PINS)} ;', 1)
	n_nets = int(re.search(r'\nNETS (\d+) ;', d).group(1))
	d = d.replace(f'\nNETS {n_nets} ;', f'\nNETS {n_nets + len(SRAM_PINS)} ;', 1)
	d = d.replace('END NETS', ''.join(
		f'    - {n} ( PIN {n} ) + USE SIGNAL ;\n' for n, _ in SRAM_PINS) + 'END NETS', 1)
	open(DST, 'w').write(d)
	xs = sorted(x_of(n) for n, _ in pins)
	print(f'{DST}: {len(pins)} signal pins, x {xs[0]/dbu}..{xs[-1]/dbu} um, '
		f'min pitch {min(b - a for a, b in zip(xs, xs[1:]))/dbu} um')


if __name__ == '__main__':
	main()
