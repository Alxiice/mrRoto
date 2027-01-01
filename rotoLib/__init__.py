"""Shapes, masks and editor of mrRoto. Runs in the environment of the plugin."""
import os
import sys

# The folder with the Qt and the NumPy of the installed Meshroom, which sets this variable.
# Last, because it also has incomplete copies of standard modules.
if "MESHROOM_FROZEN_LIB_PATH" in os.environ:
    sys.path.append(os.environ["MESHROOM_FROZEN_LIB_PATH"])
