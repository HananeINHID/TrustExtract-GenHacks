param(
    [string]$OutputRoot = ""
)
$ErrorActionPreference = "Stop"
$root = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
if (-not $OutputRoot) { $OutputRoot = Join-Path $root "build\windows\diagnostic" }
$python = Join-Path $root "local-ai\.venv\Scripts\python.exe"
$tools = Join-Path $root "build\packaging-tools"
if (-not (Test-Path $python) -or -not (Test-Path $tools)) { throw "Build prerequisites missing." }
if (Test-Path (Join-Path $OutputRoot "dist")) { throw "Output already exists. Choose a new OutputRoot." }
New-Item -ItemType Directory -Force -Path $OutputRoot | Out-Null
$oldPath = $env:PYTHONPATH
Push-Location $root
try {
    $env:PYTHONPATH = "$tools;$root\local-ai\src"
    $excluded = @("scipy", "sklearn", "pandas", "matplotlib", "pytest", "IPython",
        "notebook", "tensorflow", "keras", "jax", "torchvision", "torchaudio",
        "cv2", "datasets", "accelerate") | ForEach-Object { "--exclude-module"; $_ }
    # Transformers can import the installed optional kernels package.
    # Its dependency table is read from disk at import time.
    $kernelData = & $python -B -c "import importlib.util,pathlib; s=importlib.util.find_spec('kernels'); print(pathlib.Path(s.origin).parent / '_internals' / 'python_depends.json' if s and s.origin else '')"
    if ($LASTEXITCODE -ne 0) { throw "Could not locate optional kernels resources." }
    $resourceArguments = @()
    if ($kernelData) {
        if (-not (Test-Path -LiteralPath $kernelData)) { throw "Missing kernels dependency table." }
        $resourceArguments = @("--add-data", "${kernelData};kernels/_internals")
    }
    $arguments = @("-m", "PyInstaller", "--noconfirm", "--onedir", "--name", "TrustExtract",
        "--distpath", "$OutputRoot\dist", "--workpath", "$OutputRoot\work", "--specpath", $OutputRoot,
        "--paths", "$root\local-ai\src", "--add-data",
        "$root\local-ai\src\trustextract_local\templates;trustextract_local\templates",
        "--collect-submodules", "uvicorn") + $excluded + $resourceArguments + @("$root\packaging\windows\launcher.py")
    & $python @arguments
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed with exit code $LASTEXITCODE." }
    Write-Host "Companion: $OutputRoot\dist\TrustExtract\TrustExtract.exe"
} finally {
    $env:PYTHONPATH = $oldPath
    Pop-Location
}
