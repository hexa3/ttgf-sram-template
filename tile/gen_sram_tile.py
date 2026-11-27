#!/usr/bin/env python3
"""Add the shared-SRAM pins to Tiny Tapeout's GF180 1x1 tile template.

The standard tile (tt_block_1x1_pgvdd.def, copied unchanged from
tt-support-tools) has 43 signal pins on Metal4 along its top edge, 7.28 um
apart. An SRAM tile also needs the 79 shared-SRAM signals the multiplexer
routes to it (tt-multiplexer ol2/tt_top/tt_um_sram_tpl.v):

  outputs: sram_cs, sram_we, sram_wmask[3:0], sram_addr[8:0], sram_wdata[31:0]
  inputs:  sram_rdata[31:0]

They go into the gaps between the existing pins, two per gap (2.24 um and
4.48 um after each existing pin), same layer, size and edge as the standard
pins, so the top-level router reaches them the same way.

Usage: python3 tile/gen_sram_tile.py  (writes tile/tt_block_1x1_pgvdd_sram.def)
SPDX-License-Identifier: Apache-2.0
"""
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, 'tt_block_1x1_pgvdd.def')
DST = os.path.join(HERE, 'tt_block_1x1_pgvdd_sram.def')

SRAM_PINS = (
	[('sram_cs', 'OUTPUT'), ('sram_we', 'OUTPUT')]
	+ [(f'sram_wmask[{i}]', 'OUTPUT') for i in range(4)]
	+ [(f'sram_addr[{i}]', 'OUTPUT') for i in range(9)]
	+ [(f'sram_wdata[{i}]', 'OUTPUT') for i in range(32)]
	+ [(f'sram_rdata[{i}]', 'INPUT') for i in range(32)]
)

PIN_RE = re.compile(
	r'    - (\S+) \+ NET \S+ \+ DIRECTION \S+ \+ USE SIGNAL\n'
	r'      \+ PORT\n'
	r'        \+ LAYER (\S+) \( (-?\d+) (-?\d+) \) \( (-?\d+) (-?\d+) \)\n'
	r'        \+ PLACED \( (-?\d+) (-?\d+) \) (\S+) ;\n')


def main():
	d = open(SRC).read()
	pins = PIN_RE.findall(d)
	if len(pins) != 43:
		raise SystemExit(f'expected 43 standard pins, found {len(pins)}')
	layer, lx0, ly0, lx1, ly1 = pins[0][1:6]
	y, orient = pins[0][7], pins[0][8]
	xs = sorted(int(p[6]) for p in pins)
	dbu = int(re.search(r'UNITS DISTANCE MICRONS (\d+)', d).group(1))

	slots = []
	for x in xs[:-1]:
		for off_um in (2.24, 4.48):
			slots.append(x + int(off_um * dbu))
	if len(slots) < len(SRAM_PINS):
		raise SystemExit('not enough pin slots')
	slots.sort()

	new_pins = []
	new_nets = []
	for (name, direction), x in zip(SRAM_PINS, slots):
		new_pins.append(
			f'    - {name} + NET {name} + DIRECTION {direction} + USE SIGNAL\n'
			f'      + PORT\n'
			f'        + LAYER {layer} ( {lx0} {ly0} ) ( {lx1} {ly1} )\n'
			f'        + PLACED ( {x} {y} ) {orient} ;\n')
		new_nets.append(f'    - {name} ( PIN {name} ) + USE SIGNAL ;\n')

	n_pins = int(re.search(r'\nPINS (\d+) ;', d).group(1))
	d = d.replace(f'\nPINS {n_pins} ;', f'\nPINS {n_pins + len(SRAM_PINS)} ;', 1)
	d = d.replace('END PINS', ''.join(new_pins) + 'END PINS', 1)
	n_nets = int(re.search(r'\nNETS (\d+) ;', d).group(1))
	d = d.replace(f'\nNETS {n_nets} ;', f'\nNETS {n_nets + len(SRAM_PINS)} ;', 1)
	d = d.replace('END NETS', ''.join(new_nets) + 'END NETS', 1)
	open(DST, 'w').write(d)
	print(f'{DST}: {n_pins} + {len(SRAM_PINS)} pins')


if __name__ == '__main__':
	main()
