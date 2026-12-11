"""Where rendered demos go: art/exercise-demos/out/ by default (git-ignored); set DEMO_OUT to change it."""
import os
OUT_ROOT = os.environ.get("DEMO_OUT", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "out"))
