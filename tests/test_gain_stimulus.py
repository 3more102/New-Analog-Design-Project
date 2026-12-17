"""Check AC/DC deck input sources with ngspice, without the SKY130 PDK."""
import os
from pathlib import Path
import re
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]


class GainStimulus(unittest.TestCase):
    def test_bias_and_unit_differential_ac(self):
        for name in ('tb_ac_gain.spice', 'tb_dc_gain.spice'):
            with self.subTest(deck=name):
                sources = []
                for line in (ROOT / 'testbenches' / name).read_text().splitlines():
                    f = line.split(';', 1)[0].lower().split()
                    if (len(f) >= 3 and f[0].startswith('v')
                            and set(f[1:3]) <= {'vinp', 'vinn', 'vcm', '0'}):
                        sources.append(line)
                deck = '\n'.join([
                    'Gain input stimulus regression', *sources,
                    'Rpos vinp 0 1Meg', 'Rneg vinn 0 1Meg',
                    '.control', 'op', 'print v(vinp) v(vinn)',
                    'ac lin 1 1k 1k',
                    'let differential = real(v(vinp)-v(vinn))',
                    'let common_mode = mag((v(vinp)+v(vinn))/2)',
                    'print differential common_mode', 'quit', '.endc', '.end', '',
                ])
                result = subprocess.run(
                    [os.environ.get('NGSPICE', 'ngspice'), '-n', '-b'],
                    input=deck, text=True, capture_output=True, timeout=15,
                    check=False,
                )
                output = result.stdout + result.stderr
                self.assertEqual(result.returncode, 0, output)
                self.assertNotIn('singular matrix', output.lower(), output)
                self.assertNotIn('error', output.lower(), output)
                for signal, expected in (
                    ('v(vinp)', 0.9), ('v(vinn)', 0.9),
                    ('differential', 1.0), ('common_mode', 0.0),
                ):
                    value = re.search(
                        rf'^{re.escape(signal)}\s*=\s*([-+\d.eE]+)', output, re.M,
                    )
                    self.assertIsNotNone(value, output)
                    self.assertAlmostEqual(float(value[1]), expected, places=6)
