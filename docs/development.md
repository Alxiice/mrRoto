# Development

These commands are for those who change the code of mrRoto. Run them from the `mrRoto` folder, after
the [installation](start/installation.md).

## Tests

```
uv pip install --python venv --group dev
uv run --no-project --python venv python -m pytest
```

Set the `MESHROOM_INSTALL_DIR` environment variable to the folder of an installed Meshroom first. For
example, in PowerShell:

```powershell
$env:MESHROOM_INSTALL_DIR = "$env:LOCALAPPDATA\Programs\Meshroom"
```

!!! warning "Without this variable, many tests are skipped"

    This includes those of the editor window.

## Type checking

[Pyright](https://github.com/microsoft/pyright) checks the type hints. Pylance, in VS Code, uses it
too. It is installed with the tools of the tests:

```
uv run --no-project --python venv python -m pyright
```

## Documentation

The pages are the Markdown files of the `docs` folder. [Zensical](https://zensical.org/docs/) makes the
site from them. To see it while you write:

```
uv pip install --python venv --group docs
uv run --no-project --python venv zensical serve
```

Then open <http://localhost:8000>. A merge in `main` publishes the site.

### Pictures

A script uses the real editor to make the screenshots and the GIFs. Run it again when the interface
changes. It needs [FFmpeg](https://ffmpeg.org/), and the `MESHROOM_INSTALL_DIR` variable.

```
uv run --no-project --python venv python tools/pictures/makePictures.py png
uv run --no-project --python venv python tools/pictures/makePictures.py gif
```

To make only one, give its name, like `gifHome`.

!!! note

    `node.png` shows Meshroom, not the editor. Take this one by hand.
