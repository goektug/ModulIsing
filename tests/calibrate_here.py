"""Test scaffolding: apply this machine's calibration before a test makes secrets.

The library refuses to make secrets until a calibration has been applied (jitter.NotCalibrated).
Tests and the laptop tools go through the same entropy.check() as mdemon.py, with a calibration kept in
tests/.calibration/ (made once per machine with a shorter assessment, about a minute, and never committed).
For real use, run 'mdemon.py assess --profile <folder>' instead.
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import entropy

PROFILE = os.path.join(HERE, ".calibration")

def ensure(report=print):
    """Apply the test calibration, measuring it first if this machine has none (or its source has changed)."""
    try:
        return entropy.use_profile(PROFILE)
    except entropy.CalibrationError as e:
        report(f"test calibration: {e}; measuring this machine's timing noise once (about a minute) ...")
    cal = entropy.assess(runs=1, report=lambda line: None)
    if cal["fold"] is None:
        sys.exit("this machine's timing noise cannot reach delta <= 2^-64: tests that make secrets cannot run here")
    entropy.save(PROFILE, cal)
    return entropy.use_profile(PROFILE)
