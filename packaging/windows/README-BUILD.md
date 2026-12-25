# Windows distribution build

Build on 64-bit Windows with the project's Python environment, Node.js,
the frontend dependencies, the approved model files, PyInstaller, and Inno Setup 6.

The build script defaults to `local-ai/.venv/Scripts/python.exe`,
`build/packaging-tools`, and `build/inno-setup/ISCC.exe`.
Install build tools in the ignored build directory or supply the compiler path:

```powershell
& .\local-ai\.venv\Scripts\python.exe -m pip install --target .\build\packaging-tools pyinstaller
.\packaging\windows\build.ps1 -ISCC "C:\path\to\ISCC.exe"
```

The model directory is
`local-ai/model_artifacts/fine_tuned/xlm_roberta`. Only the five inference
artifacts listed in the Inno script are included. Confirm redistribution rights
before sharing the installer.

The frontend build excludes developer environment files and inherited
`VITE_` variables. The resulting package has not been validated for production
cloud extraction. Local pairing configuration is not distributed. Production
deployment needs an authorized configuration process and end-to-end validation.

The output is written to `release/`. Build outputs and the installer are
ignored by Git. Run the clean Windows VM acceptance tests before distribution.
