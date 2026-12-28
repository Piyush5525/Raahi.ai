import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).parent))
import no_outside

no_outside.on()
import os

os.environ["RAAHI_ZERO_COST"] = "true"  # whatever the owner switched on in .env: a test never asks a service that sends a bill
