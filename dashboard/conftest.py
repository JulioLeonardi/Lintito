import sys
from pathlib import Path

# Flat sibling imports (`from queries import ...`), mirroring the enforcer's
# test setup: put the dashboard dir on sys.path so its modules import under pytest.
sys.path.insert(0, str(Path(__file__).resolve().parent))
