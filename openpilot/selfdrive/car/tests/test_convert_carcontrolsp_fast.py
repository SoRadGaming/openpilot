"""FORK(CPU): retired at sync1207 - convert_carControlSP() is gone.

push16 gave convert_carControlSP() a fast path that skipped to_dict() (card calls it every frame), and this module
checked that it built the same dataclasses as the general path: on every carControlSP of route 157 and on a seeded fuzz.
sunnypilot #2146 removed the conversion: card now hands CI.apply the capnp reader of carControlSP as it arrives
(card.py controls_update), cheaper than either path was. Nothing is left to compare. test_car_control_sp_seam.py checks
instead that the Honda CarController sends the same frames from the reader as from push20's dataclass.

Kept as this note so the push16 history stays findable; the file can be deleted outright.
"""
import unittest


@unittest.skip("retired at sync1207: sunnypilot #2146 removed convert_carControlSP() (see the module docstring)")
class TestConvertCarControlSPFast(unittest.TestCase):
  def test_retired(self):
    pass
