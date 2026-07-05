import sys
import types
from pathlib import Path

# The action modules use flat sibling imports (`from config import ...`), so the
# enforcer directory must be on sys.path for them to import under pytest.
ENFORCER_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ENFORCER_DIR))

# Stub the heavy external deps (PyGithub, litellm) so the modules import without
# them installed. Tests patch the names each module binds at import time
# (e.g. diff.Github, comment.Github, llm.litellm), so these stubs only need to
# exist — their attributes are never called directly.
if "github" not in sys.modules:
    github_stub = types.ModuleType("github")
    github_stub.Github = object
    sys.modules["github"] = github_stub

if "litellm" not in sys.modules:
    litellm_stub = types.ModuleType("litellm")
    litellm_stub.completion = None
    sys.modules["litellm"] = litellm_stub
