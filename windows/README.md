# Windows user-level models for Weasel

This package installs prebuilt x64 modules for Nova and Japanese Zenzai plus the two pinned GGUF model files. It does not build on Windows and does not install or replace Weasel.

## Install and deploy

From this directory, run in a normal (non-elevated) PowerShell session:

```powershell
.\Install-RimeModels.ps1 -DryRun
.\Install-RimeModels.ps1 -SelfTest
.\Install-RimeModels.ps1
```

The installer checks `HKCU\Software\Rime\Weasel\RimeUserDir`. If set, it must resolve to `%APPDATA%\Rime`; a different location is rejected rather than written. Modules, model files and their runtime manifests are installed only beneath `%APPDATA%\Rime\sbzr-nova-local` and `%APPDATA%\Rime\sbzr-japanese-local`. Verified download cache files are kept under `%LOCALAPPDATA%\Triweave\RimeModels`. Existing shortcut dictionaries and user data are not enumerated, replaced, or deleted. Existing model/module files with unexpected contents cause a refusal.

No deployment or restart is triggered. After installation, use **Deploy** from the Rime tray menu, or run the already-installed user-level `WeaselDeployer.exe /deploy` yourself. This package never invokes an admin Weasel installer, accesses HKLM, or writes to Program Files. `-SelfTest` exercises package copying in an automatically removed temporary directory and preserves a sentinel shortcut dictionary; it does not deploy.

## Fixed models and runtime

- Nova v1: `gpt2.gguf`, GitHub release URL, SHA-256 `b72e0c8728e05454677373c700aba7860c8595c589d73b39683e3de2671708e3`.
- Zenz v3.2 Small Q5_K_M: Hugging Face revision `ef3e66e3665fe6a19598e6578e9b88a994b647fd`, SHA-256 `29c223d4c23327b80fd13ebb5ab2555057a46317997d5da391584ffbef0db673`.
- The PE modules import Lua functions from the host-provided `rime.dll`, and their PE import tables request `lua_newuserdatauv` (Lua 5.4 API). Weasel/Lua versions vary; compatibility with the target Weasel build is **not verified** and must be tested on the actual Windows machine. This package does not alter or replace system `rime.dll`.
- Both modules import `libc++.dll` and `libunwind.dll`; matching x64 LLVM-MinGW runtime DLLs are shipped alongside each module. See `artifacts/LLVM-MINGW-LICENSE.TXT`.

## Build evidence and acceptance boundary

The included DLLs are the existing x64 outputs from `/dev/shm/rime-windows-models-cache/build-{japanese,nova}-x64`. PE inspection confirms `rime.dll`, `KERNEL32.dll`, `ADVAPI32.dll`, `msvcrt.dll`, `libc++.dll`, and `libunwind.dll` dependencies; the Lua imports are delegated to `rime.dll`. We have no Windows host here: installer execution under PowerShell, Weasel deployment, actual imports and model behavior remain unaccepted until tested on Windows.
