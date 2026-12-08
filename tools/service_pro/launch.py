"""Entry point for the bundled interpreter running in isolated mode."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from service import main

main()
