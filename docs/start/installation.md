# Install mrRoto

## What you need

[Meshroom](https://github.com/alicevision/Meshroom/releases) 2026.1 or newer, with AliceVision.

If you run Meshroom from its sources, follow [Install from the sources](#install-from-the-sources)
instead: mrRoto then needs more libraries.

## Steps

1. **Close Meshroom,** and open a terminal in its folder. With the Windows installer, this folder is
   `$env:LOCALAPPDATA\Programs\Meshroom`.

2. **Tell Meshroom where to find mrRoto.** You only do this once:

    === "Windows (PowerShell)"

        ```powershell
        .\meshroom_plugins.exe registry add https://raw.githubusercontent.com/Alxiice/mrRoto/HEAD/mrRoto.json
        ```

    === "Linux"

        ```bash
        ./meshroom_plugins registry add https://raw.githubusercontent.com/Alxiice/mrRoto/HEAD/mrRoto.json
        ```

3. **Install mrRoto,** with its libraries:

    === "Windows (PowerShell)"

        ```powershell
        .\meshroom_plugins.exe install mrRoto
        ```

    === "Linux"

        ```bash
        ./meshroom_plugins install mrRoto
        ```

4. **Start Meshroom.**

mrRoto is now in the `plugins/mrRoto` folder of Meshroom.

## Check that it works

In the **Graph Editor** of Meshroom, right-click and search for `Roto`. If the node is there, mrRoto
is installed.

If not, see [Troubleshooting](../troubleshooting.md#the-roto-node-is-not-in-meshroom).

[Fix your first mask](firstMask.md){ .md-button .md-button--primary }

## Update mrRoto

Close Meshroom, and open a terminal in its folder. Remove mrRoto, then install it again:

=== "Windows (PowerShell)"

    ```powershell
    .\meshroom_plugins.exe remove mrRoto
    .\meshroom_plugins.exe install mrRoto
    ```

=== "Linux"

    ```bash
    ./meshroom_plugins remove mrRoto
    ./meshroom_plugins install mrRoto
    ```

The `update` command of Meshroom 2026.1 does not find the plugins that are already installed.

## Install from the sources

Do this instead to change the code of mrRoto. You also need:

- [Git](https://git-scm.com/), to download mrRoto.
- [uv](https://docs.astral.sh/uv/getting-started/installation/), to install its libraries.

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

    The other libraries, like Qt, come from Meshroom. If you run Meshroom from its sources, add
    `--group dev` to the last command, to install them too.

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
