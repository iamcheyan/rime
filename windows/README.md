# Windows user-level model installers for Weasel

This branch provides two independent PowerShell installers: [Install-NovaModel.ps1](Install-NovaModel.ps1) for Chinese Nova v1 and [Install-ZenzModel.ps1](Install-ZenzModel.ps1) for Japanese Zenzai v3.2. They use prebuilt x64 DLLs and do not compile native code on Windows.

## Requirements and limits

- An existing **x64 Weasel installation**. Installing/registering Weasel itself may require an administrator; these scripts do not install or modify Weasel.
- A Weasel `rime.dll` that exports the Lua 5.4 API functions used by these modules. The scripts read the installed Weasel registry path, or accept `-WeaselDll <path>`. They parse the PE export table, check the architecture and required Lua function exports, and check the bundled module entry point. These preflight checks are necessary, but do not prove full runtime ABI compatibility.
- A normal, non-elevated Windows user session, PowerShell 5.1 or later, and internet access to the model hosts.
- About 182 MiB for both GGUF models, plus about 9 MiB for native modules and their LLVM runtime DLLs. No compiler, API key, or discrete GPU is needed.

The current package is x64 only. It imports Lua functions from the host `rime.dll` and ships `libc++.dll` and `libunwind.dll` beside each module. The Lua filters now preload the adjacent runtime DLLs before calling `package.loadlib` for the native model module. `libunwind.dll` is loaded before `libc++.dll`, because `libc++.dll` imports `libunwind.dll`; loading the dependent DLL first avoids a Windows loader failure. **The exact Weasel/Lua ABI and candidate ranking have not yet been accepted on a Windows machine.** A passing preflight or a successful file copy is not proof that Weasel loaded the model.

The scripts support the standard `%APPDATA%\Rime` user directory (or the same path declared by HKCU `RimeUserDir`). They refuse elevated sessions, unexpected existing files, missing Lua exports, and other `RimeUserDir` locations. They write model caches under `%LOCALAPPDATA%\Triweave\RimeModels` and runtime files below `%APPDATA%\Rime`. They never write HKLM or Program Files, run an elevated installer, deploy Rime, or restart Weasel.

## Install schemas and dictionaries

Clone this branch, then open PowerShell in the repository directory. Python 3 and Git are needed for the schema installer:

```powershell
git clone --branch feature/windows-user-models https://github.com/iamcheyan/rime.git
cd rime
py -3 scripts/install-rime.py --frontend weasel --language all --no-deploy
```

This installs the schemas, dictionaries, and the bundled x64 Nova/Zenz modules, then downloads each selected model's GGUF into the user directory. In the Weasel tray menu, choose **Deploy**. Use `--skip-model` to install schemas only. Choose `jaroomaji` for Japanese input. If PowerShell blocks a locally cloned script, a process-scoped policy can be used for this PowerShell window only:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

A machine policy may disallow this; do not change a managed policy.

## Run a real model smoke test

The diagnostic above checks files. To test the actual model path, run the bundled Rime smoke test. It loads the real Weasel `rime.dll`, initializes Rime with the real user/shared data directories, selects each schema, types a fixed Chinese or Japanese input, prints the first candidates, and commits with Space. With `RIME_MODEL_DIAGNOSTIC_LOG` set by the wrapper, the Lua filters also print `model_load_ok`, `scorer_ready`, `score_ok`, or the exact native-load/score error.

```powershell
.\windows\Test-RimeModels.ps1
```

For guided interactive testing, use:

```powershell
.\windows\Test-RimeModels.ps1 -Interactive -KeepWorkDir
```

The program then shows a `rime-test>` prompt. Useful commands:

```text
:help
:demo zh
:demo ja
:schema zh
:on
:off
:status
:log
:quit
```

For Japanese, the guided flow is: `:schema ja`, `:on`, type `kawanikakaru`, type `:space`, then type `hashi`. This creates the committed context that Zenzai needs. For Chinese, use `:demo zh`; it tries several long, dictionary-backed codes until `score_ok` appears. You can also type any code yourself. The prompt prints candidates, Space commits, and new model log lines immediately.

For a retained log and explicit Weasel DLL:

```powershell
.\windows\Test-RimeModels.ps1 -WeaselDll 'C:\path\to\rime.dll' -KeepWorkDir
```

Interpretation:

- `HOST_LOADED`, `SCHEMA_SELECTED`, candidates, and `SPACE_COMMIT` mean the embedded Rime smoke process ran successfully.
- `model_load_ok` and `scorer_ready` mean the native module and GGUF were loaded by the Lua filter.
- `score_ok` means the model was called for the fixed candidate batch.
- `module_load_failed`, `model_load_failed`, `score_failed`, `scorer_unavailable`, or a non-zero exit code identify the failing stage. The full native error is printed after the tab.
- A model being loaded does not guarantee that its score will change the first candidate; compare the printed off/on candidate lists and scores/log lines.

The smoke test is a separate Rime process, not the already-running Weasel GUI process. It is intended to distinguish model/DLL/Rime failures from GUI deployment or schema-selection problems.

## Diagnose an installation that does not work

Run the read-only diagnostic from the same repository directory. It does not download, copy, deploy, restart, or modify registry settings:

```powershell
.\windows\Diagnose-RimeModels.ps1
.\windows\Diagnose-RimeModels.ps1 -Json > rime-model-diagnostic.json
```

The report checks the Rime user directory, x64 architecture, Lua 5.4 exports from Weasel `rime.dll`, model SHA-256 values, `runtime.txt`, native DLL entry points, bundled runtime DLLs, and readable Rime logs. A non-zero exit code means at least one required check failed. If registry discovery cannot find `rime.dll`, pass it explicitly:

```powershell
.\windows\Diagnose-RimeModels.ps1 -WeaselDll 'C:\path\to\rime.dll'
```

Interpret the first failure rather than reinstalling blindly:

- **Rime user directory / runtime manifest**: the model was installed into a different directory, or the manifest is missing/changed.
- **model SHA-256**: the download is incomplete or was replaced; run the matching installer again.
- **x64 / Lua 5.4 exports**: the installed Weasel build is not compatible with these x64 Lua 5.4 modules.
- **native DLL entry / runtime DLL**: the packaged module is missing or corrupted.
- **all file checks pass but typing is unchanged**: deploy from the Weasel tray menu, confirm the matching schema and hotkey, then compare the same candidate with the model off and on. The diagnostic cannot prove inference from a switch state alone, and the current package still lacks Windows real-machine acceptance.

The diagnostic is intentionally read-only. Save the `-Json` output when reporting a problem, but redact user names and local paths if sharing it publicly.

## Install Chinese Nova

Run the dry run and package self-test first, then install Nova v1:

```powershell
.\windows\Install-NovaModel.ps1 -DryRun
.\windows\Install-NovaModel.ps1 -SelfTest
.\windows\Install-NovaModel.ps1
```

The installer downloads `gpt2.gguf`, verifies its pinned SHA-256, and places the model and hashed native module under `%APPDATA%\Rime\sbzr-nova-local`.

## Install Japanese Zenzai

There are two Zenzai v3.2 variants. They use the same Japanese tokenizer and native scoring DLL, but different GGUF weights:

| Variant | Size | Network | Parameters | Intended use |
|---|---:|---:|---:|---|
| `small` | about 70 MiB | more context capacity/quality | 95.1M | default, best quality |
| `xsmall` | about 20 MiB | lower memory and faster startup | 25.6M | low-resource machines or quick testing |

The smaller model is not a higher-quality compressed copy of Small: it is a separately trained smaller architecture (6 blocks / 512 hidden / 8 heads instead of 12 / 768 / 12). The project’s upstream reference reports roughly 8 ms for Small and 2.5 ms for XSmall on Apple Silicon; Windows hardware, build, context and candidate count can differ. Treat these as reference values, not a Windows benchmark.

Default Small:

```powershell
.\windows\Install-ZenzModel.ps1 -Model small -DryRun
.\windows\Install-ZenzModel.ps1 -Model small -SelfTest
.\windows\Install-ZenzModel.ps1 -Model small
```

Optional XSmall:

```powershell
.\windows\Install-ZenzModel.ps1 -Model xsmall -DryRun
.\windows\Install-ZenzModel.ps1 -Model xsmall -SelfTest
.\windows\Install-ZenzModel.ps1 -Model xsmall
```

The installer downloads the selected pinned GGUF, verifies SHA-256, and installs it as `model.gguf` under `%APPDATA%\Rime\sbzr-japanese-local`. You can also download a recognized Small/XSmall GGUF yourself and specify it; the SHA-256 must match one of the pinned variants:

```powershell
.\windows\Install-ZenzModel.ps1 -ModelPath 'C:\Users\you\Downloads\ggml-model-Q5_K_M.gguf'
```

Changing Small to XSmall replaces only the model file; the native DLL stays the same. Deploy from the Weasel tray menu after changing variants. The Lua filter does not need a separate model name: it always reads `model.gguf`.

After installing either or both models, choose **Deploy** from the Weasel tray menu. The scripts deliberately leave deployment to the user. In `sbzr`, use **Ctrl+Shift+F8** to toggle Nova. In `jaroomaji`, use **Ctrl+Shift+J** to toggle Zenz. Compare candidates with each model off and on; a visible switch state alone does not establish successful native loading or reranking.

## Fixed model versions

- Nova v1 `gpt2.gguf`: SHA-256 `b72e0c8728e05454677373c700aba7860c8595c589d73b39683e3de2671708e3`.
- Zenz v3.2 Small Q5_K_M `model.gguf`: revision `ef3e66e3665fe6a19598e6578e9b88a994b647fd`, SHA-256 `29c223d4c23327b80fd13ebb5ab2555057a46317997d5da391584ffbef0db673`.
- Zenz v3.2 XSmall Q5_K_M `model.gguf`: revision `42cab8392a3727d1cf80932cf2275b7d523fbb9f`, SHA-256 `00c64b3d318045a708d0cad5434faccab10f5481a49e6362864551fd0995fa58`.

The DLLs and LLVM-MinGW runtime DLLs are versioned in `windows/artifacts/`. For reproducible source builds see `scripts/install-nova-model.py`, `scripts/install-japanese-gpt2.py`, and their pinned CMake configurations.
