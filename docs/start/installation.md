# Install mrRoto

## What you need

- [Meshroom](https://github.com/alicevision/Meshroom) with AliceVision.
- [Git](https://git-scm.com/), to download mrRoto.
- [uv](https://docs.astral.sh/uv/getting-started/installation/), to install its libraries.

## Steps

1. **Download mrRoto.** Open a terminal in the folder where you keep your plugins, then run:

    ```
    git clone https://github.com/Alxiice/mrRoto.git
    cd mrRoto
    ```

2. **Install its libraries.** They go in a `venv` folder, inside `mrRoto`:

    ```
    uv venv --python 3.11 venv
    uv pip install --python venv -r pyproject.toml
    ```

3. **Tell Meshroom where mrRoto is.** Add the `mrRoto` folder to the `MESHROOM_PLUGINS_PATH`
   environment variable. Replace the path with yours.

    !!! warning "Do you already use other plugins?"

        On Windows, this command replaces the variable. Put all your plugins in it, separated by
        `;`. On Linux, separate them with `:`.

    === "Windows"

        ```powershell
        setx MESHROOM_PLUGINS_PATH "C:\path\to\mrRoto"
        ```

    === "Linux"

        ```bash
        echo 'export MESHROOM_PLUGINS_PATH="/path/to/mrRoto"' >> ~/.profile
        ```

        Then log out and log in again.

4. **Start Meshroom.** If it was open, close it first.

!!! warning "Keep the name `venv`"

    Meshroom looks for this exact folder name.

??? question "Which version of Python?"

    mrRoto works with Python 3.10, 3.11 and 3.12. Use the same version as your Meshroom. It is 3.11
    for the Windows installer, as in the commands above.

## Check that it works

In the **Graph Editor** of Meshroom, right-click and search for `Roto`. If the node is there, mrRoto
is installed.

If not, see [Troubleshooting](../troubleshooting.md#the-roto-node-is-not-in-meshroom).

[Fix your first mask](firstMask.md){ .md-button .md-button--primary }
