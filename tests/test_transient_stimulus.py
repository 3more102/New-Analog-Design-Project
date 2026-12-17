"""Check the transient deck's actual input pulse without loading the PDK."""
import os
from pathlib import Path
import re
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]


class TransientStimulus(unittest.TestCase):
    def test_input_levels_and_duty_cycle(self):
        deck = (ROOT / 'testbenches' / 'tb_transient.spice').read_text()
        sources = [line for line in deck.splitlines()
                   if line.startswith(('VCM ', 'VPUL '))]
        fixture = '\n'.join([
            'Transient input stimulus', *sources, 'Rload vinp 0 1meg',
            '.control', 'tran 2n 8u',
            'meas tran low find v(vinp) at=0.5u',
            'meas tran high find v(vinp) at=2u',
            'meas tran width trig v(vinp) val=0.9 rise=1 '
            'targ v(vinp) val=0.9 fall=1',
            'quit', '.endc', '.end', '',
        ])
        result = subprocess.run(
            [os.environ.get('NGSPICE', 'ngspice'), '-n', '-b'],
            input=fixture, text=True, capture_output=True, timeout=15,
            check=False,
        )
        output = result.stdout + result.stderr
        for label, expected, tolerance in (
            ('low', 0.2, 1e-6), ('high', 1.6, 1e-6),
            ('width', 5e-6, 2e-9),
        ):
            with self.subTest(measurement=label):
                match = re.search(rf'^{label}\s*=\s*([-+\d.eE]+)', output, re.M)
                self.assertIsNotNone(match, output)
                self.assertAlmostEqual(float(match[1]), expected, delta=tolerance)
