"""Exercise the real stability deck with an analytically known surrogate DUT."""
import math
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest


DECK = Path(__file__).resolve().parents[1] / "testbenches" / "tb_stability.spice"


@unittest.skipUnless(shutil.which("ngspice"), "ngspice is required")
class StabilityReturnRatio(unittest.TestCase):
    def run_deck(self, cwd, gm):
        (cwd / "spice").mkdir()
        (cwd / "results").mkdir()
        (cwd / "spice" / "sky130_models.spice").write_text("* surrogate model\n")
        (cwd / "spice" / "opamp_subcircuit.spice").write_text(
            ".subckt opamp_two_stage vinp vinn vout vdd vss\n"
            f"GDRV 0 vout vinp vinn {gm}\n"
            "RDOM vout 0 1k\n"
            "CDOM vout 0 1u\n"
            ".ends\n"
        )
        run = subprocess.run(["ngspice", "-n", "-b", str(DECK)], cwd=cwd,
                             text=True, capture_output=True, timeout=20)
        log = run.stdout + run.stderr
        self.assertEqual(run.returncode, 0, log)

        return log

    def test_single_pole_has_known_loop_gain_and_phase_margin(self):
        with tempfile.TemporaryDirectory() as tmp:
            cwd = Path(tmp)
            log = self.run_deck(cwd, gm=1)
            self.assertNotIn("Error:", log)

            def metric(name):
                m = re.search(r"(?mi)^\s*" + name + r"\s*=\s*([-+.0-9eE]+)", log)
                self.assertIsNotNone(m, log)
                return float(m.group(1))

            tau = 1000 * (1e-6 + 5e-12)  # Deck includes CL=5pF.
            expected_gain = 20 * math.log10(1000 / math.hypot(1, 2 * math.pi * 10 * tau))
            expected_ugf = math.sqrt(1000**2 - 1) / (2 * math.pi * tau)
            expected_margin = 180 - math.degrees(math.atan(2 * math.pi * expected_ugf * tau))
            with self.subTest(metric="gain"):
                self.assertAlmostEqual(metric("dc_gain"), expected_gain, delta=0.01)
            with self.subTest(metric="unity crossing"):
                self.assertAlmostEqual(metric("ugf_freq"), expected_ugf,
                                       delta=expected_ugf * 0.002)
            with self.subTest(metric="phase margin"):
                self.assertAlmostEqual(metric("pm"), expected_margin, delta=0.03)
            with self.subTest(metric="output data"):
                self.assertGreater((cwd / "results" / "stability_raw.txt").stat().st_size, 0)
                row = (cwd / "results" / "stability_mag.txt").read_text().splitlines()[0]
                self.assertAlmostEqual(float(row.split()[-1]), 60, delta=0.01)

    def test_no_crossing_does_not_claim_a_phase_margin(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = self.run_deck(Path(tmp), gm=0.0005)
            self.assertIn("phase margin unavailable", log)
            self.assertNotRegex(log, r"(?mi)^\s*pm\s*=")
            self.assertNotIn("Error:", log)


if __name__ == "__main__":
    unittest.main()
