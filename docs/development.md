# Development

These commands are for those who change the code of mrRoto. Run them from the `mrRoto` folder, after
the [installation from the sources](start/installation.md#install-from-the-sources).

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

On Linux, Python also needs the libraries of AliceVision:

```
export MESHROOM_INSTALL_DIR=/path/to/Meshroom
export LD_LIBRARY_PATH=$MESHROOM_INSTALL_DIR/aliceVision/lib64
```

!!! warning "Without this variable, many tests are skipped"

    This includes those of the editor window.

To see which lines the tests run:

```
uv run --no-project --python venv python -m coverage run -m pytest
uv run --no-project --python venv python -m coverage report -m
```

This only counts the Python code, not the QML files.

## Checks of the code

These tools are installed with those of the tests:

- [Ruff](https://docs.astral.sh/ruff/) finds probable mistakes and checks the style.
- [Pyright](https://github.com/microsoft/pyright) checks the type hints. Pylance, in VS Code, uses it
  too.
- [qmllint](https://doc.qt.io/qt-6/qtqml-tooling-qmllint.html) checks the QML files.

```
uv run --no-project --python venv ruff check
uv run --no-project --python venv python -m pyright
uv run --no-project --python venv pyside6-qmllint (Get-ChildItem rotoLib/editor/qml/*.qml)
```

??? question "On Linux, or without PowerShell"

    Replace the last command with this one. `qmllint` needs the full path of the files.

    ```
    uv run --no-project --python venv pyside6-qmllint "$PWD"/rotoLib/editor/qml/*.qml
    ```

## On GitHub

GitHub runs the tests and these checks in each pull request, and after each merge in `main`. It uses
Linux, and the version of Meshroom written in `.github/workflows/tests.yml`.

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

They show the sequence of `examples/sailboat`. To change it, edit `tools/pictures/scene.py`, then run
it before the two commands above:

```
uv run --no-project --python venv python tools/pictures/scene.py
```

!!! note

    `node.png` shows Meshroom, not the editor. Take this one by hand.
