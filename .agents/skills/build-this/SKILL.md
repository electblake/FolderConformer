---
name: build-this
description: Build the FolderConformer Windows installer and generate its SHA-256 checksum.
---

# Build This

Test only the changed behavior. Never run Setup.

From the repository root, run [build.py](../../../packaging/build.py) in PowerShell with `ISCC_PATH` set to the Inno Setup compiler.

```powershell
.venv/Scripts/python.exe packaging/build.py
```

After a successful build, write the checksum beside the installer.

```powershell
$version = .venv/Scripts/python.exe -c "import tomllib; print(tomllib.load(open('pyproject.toml', 'rb'))['project']['version'])"
$exe = Get-Item "dist/installer/FolderConformer-$version-windows-amd64-Setup.exe"
$hash = (Get-FileHash $exe.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
"$hash  $($exe.Name)" | Set-Content "$($exe.FullName).sha256" -Encoding ascii
```
