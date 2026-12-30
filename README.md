# mrRoto

Draw, animate and correct masks by hand, inside [Meshroom](https://github.com/alicevision/Meshroom).

Automatic masks are rarely perfect: an arm is missing for a few frames, or a lamp post is kept by
mistake. mrRoto lets you fix these frames with animated shapes, or draw a mask from scratch. The
result is a folder of masks that the other nodes read like any other.

**Status:** in development, not usable yet.

## Installation

mrRoto needs Meshroom with AliceVision, Python 3.10 to 3.12, and [uv](https://docs.astral.sh/uv/).

1. From this folder, create the virtual environment of the plugin. It must be named `venv`, and
   use the same Python version as Meshroom: 3.11 for the Windows installer.

   ```
   uv venv --python 3.11 venv
   uv pip install --python venv -r pyproject.toml
   ```

2. Add this folder to the `MESHROOM_PLUGINS_PATH` environment variable, and start Meshroom.

## Tests

```
uv pip install --python venv --group dev
uv run --no-project --python venv python -m pytest
```

## Licence

mrRoto is released under the [Mozilla Public License 2.0](LICENSE).
