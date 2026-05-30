"""Compilers: the cell model -> vendor-specific config (Tier 2).

One neutral model, many backends. Opentrons ships first; Hamilton STAR would be
a sibling module here, proving the IR is not Opentrons-shaped.
"""

from cellforge.compilers.opentrons import compile_opentrons_protocol

__all__ = ["compile_opentrons_protocol"]
