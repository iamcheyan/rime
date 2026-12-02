# Windows user-level model installers for Weasel

Use `scripts/install-rime.py` on `main` for a fresh install. The separate PowerShell installers add models to existing schemas, check the Weasel host, and let you choose Zenzai XSmall.

## Requirements and limits

- Install Weasel with Lua support first. Models require **x64 Weasel with a `rime.dll` that exports the required Lua 5.4 API**. The scoring modules and their `libunwind.dll` and `libc++.dll` dependencies are prebuilt. The Lua filters preload `libunwind.dll` before `libc++.dll`.
- Use Git and Python 3 for the combined installer. Run the model-only scripts in a normal, non-elevated session with PowerShell 5.1 or later. Nova and Zenzai Small total about 181 MiB of downloads. Allow disk space for both the cache and the installed weights.
- The Python installer defaults to `%APPDATA%\Rime` without reading Weasel’s `RimeUserDir` registry setting. Use `--rime-dir PATH` for a custom location. When installing models, it verifies the bundled scoring DLL and weight hashes. Use the diagnostic below to check the host DLL.
- The PowerShell installers check host architecture, Lua exports, and the bundled module. They use `%APPDATA%\Rime` and reject a different `RimeUserDir` registered in HKCU. They discover the host via the Weasel installation registry keys or accept `-WeaselDll 'C:\path\to\rime.dll'`. They cache weights under `%LOCALAPPDATA%\Triweave\RimeModels` and leave deployment to the user. If a managed policy blocks PowerShell scripts, follow your organization’s policy.

## Install schemas and dictionaries

Clone `main` into a regular folder and run the installer from the checkout:

```powershell
git clone --branch main https://github.com/iamcheyan/rime.git
cd rime
py -3 scripts/install-rime.py --frontend weasel --language all --no-deploy
```

`all` adds five schemas, including mixed input. Use `chinese`, `japanese`, or `english` for a smaller install. The installer uses the bundled DLLs and downloads verified Nova v1 and/or Zenzai v3.2 Small weights for the selected languages. Add `--skip-model` for schemas and dictionaries only, or to keep an existing XSmall installation. Add `--dry-run` to preview the destination and model plan without writing files. The preview may still fetch Japanese dictionary dependencies.

Choose **Deploy** from the Weasel tray menu after installation. Toggle Nova with **Ctrl+Shift+F8** in `sbzr` or `sbzr_pinyin`, or Zenzai with **Ctrl+Shift+J** in `jaroomaji`. Compare the same input and context with the model off and on.

## Run a real model smoke test

```powershell
.\windows\Test-RimeModels.ps1 -Interactive -KeepWorkDir
```

Use `:demo zh` for double pinyin or `:demo ja` for Japanese with committed context. Look for `model_load_ok` and `score_ok` for the language being tested. The separate Rime process uses the selected user data directory and can write learning data. To test with a copy or a custom installation, pass `-RimeUserDir PATH` (`%APPDATA%\Rime` by default). Compatibility and ranking in the Weasel GUI still need real-machine verification. See the [interactive test guide](https://rime.iamcheyan.com/models/testing.html) for commands, examples, and log interpretation.

## Diagnose an installation that does not work

Run the read-only diagnostic from the checkout:

```powershell
.\windows\Diagnose-RimeModels.ps1
.\windows\Diagnose-RimeModels.ps1 -Json > rime-model-diagnostic.json
```

The report checks paths, hashes, `runtime.txt`, DLL architecture and exports, runtime DLL presence, and readable Rime logs. It checks both models and expects Zenzai Small. Missing files for a model you skipped or a hash mismatch for a verified XSmall can produce exit code 2. Compare XSmall against its own pinned hash below before treating the report as a download failure. If registry discovery cannot find `rime.dll`, pass `-WeaselDll 'C:\path\to\rime.dll'`.

Review output locally and redact typed or committed text, usernames, and paths before sharing excerpts.

## Install Chinese Nova

For a model-only install, first set up the Chinese schemas and their Lua files using `--language chinese --skip-model` (or `all`). `-DryRun` checks the package and host. `-SelfTest` stages files in a temporary directory. Use the interactive test after installation to check inference.

```powershell
.\windows\Install-NovaModel.ps1 -DryRun
.\windows\Install-NovaModel.ps1 -SelfTest
.\windows\Install-NovaModel.ps1
```

The script verifies `gpt2.gguf` and installs it alongside the native DLL under `%APPDATA%\Rime\sbzr-nova-local`.

## Install Japanese Zenzai

For a model-only install, first set up the Japanese schema and its Lua files using `--language japanese --skip-model` (or `all`). The PowerShell installer defaults to Small (70.5 MiB). For XSmall (20 MiB), replace `small` with `xsmall` in each command.

```powershell
.\windows\Install-ZenzModel.ps1 -Model small -DryRun
.\windows\Install-ZenzModel.ps1 -Model small -SelfTest
.\windows\Install-ZenzModel.ps1 -Model small
```

The script verifies the selected GGUF and installs it as `model.gguf` under `%APPDATA%\Rime\sbzr-japanese-local`. You can also pass a local file whose SHA-256 matches a pinned variant:

```powershell
.\windows\Install-ZenzModel.ps1 -ModelPath 'C:\Users\you\Downloads\ggml-model-Q5_K_M.gguf'
```

Both variants share the same native DLL. Choose **Deploy** from the Weasel tray menu after installing either model or changing variants. The combined Python installer recognizes the Small hash for Japanese and can replace XSmall with Small on a later model-enabled run.

## Fixed model versions

- Nova v1 `gpt2.gguf`: SHA-256 `b72e0c8728e05454677373c700aba7860c8595c589d73b39683e3de2671708e3`.
- Zenz v3.2 Small Q5_K_M `model.gguf`: revision `ef3e66e3665fe6a19598e6578e9b88a994b647fd`, SHA-256 `29c223d4c23327b80fd13ebb5ab2555057a46317997d5da391584ffbef0db673`.
- Zenz v3.2 XSmall Q5_K_M `model.gguf`: revision `42cab8392a3727d1cf80932cf2275b7d523fbb9f`, SHA-256 `00c64b3d318045a708d0cad5434faccab10f5481a49e6362864551fd0995fa58`.

The DLLs and LLVM-MinGW runtime DLLs are versioned in `windows/artifacts/`. For reproducible source builds see `scripts/install-nova-model.py`, `scripts/install-japanese-gpt2.py`, and their pinned CMake configurations.
