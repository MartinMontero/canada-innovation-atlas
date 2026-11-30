import os
import sys

# Make the project root importable so tests can `import pipeline.sources.*`.
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
