param(
    [string]$Python = "",
    [string]$ISCC = ""
)
$ErrorActionPreference = "Stop"
$root = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
if (-not $Python) { $Python = Join-Path $root "local-ai\.venv\Scripts\python.exe" }
if (-not $ISCC) { $ISCC = Join-Path $root "build\inno-setup\ISCC.exe" }
$tools = Join-Path $root "build\packaging-tools"
$output = Join-Path $root "build\windows"
$model = Join-Path $root "local-ai\model_artifacts\fine_tuned\xlm_roberta"
foreach ($name in @("config.json", "label2id.json", "model.safetensors", "tokenizer.json", "tokenizer_config.json")) {
    if (-not (Test-Path (Join-Path $model $name))) { throw "Missing model artifact: $name" }
}
foreach ($path in @($Python, $ISCC, $tools)) {
    if (-not (Test-Path $path)) { throw "Build prerequisite missing: $path" }
}
function Invoke-BuildCommand {
    param([string]$Program, [string[]]$Arguments)
    & $Program @Arguments
    if ($LASTEXITCODE -ne 0) { throw "Build command failed: $Program (exit $LASTEXITCODE)" }
}
Push-Location $root
$previousPythonPath = $env:PYTHONPATH
$previousVite = @{}
try {
    # Keep developer Vite settings out of the distribution build.
    Get-ChildItem Env:VITE_* | ForEach-Object {
        $previousVite[$_.Name] = $_.Value
        Remove-Item "Env:$($_.Name)"
    }
    Invoke-BuildCommand "npm.cmd" @("--prefix", "frontend", "run", "build", "--", "--config", "vite.distribution.config.ts")
    $env:PYTHONPATH = "$tools;$root\local-ai\src"
    New-Item -ItemType Directory -Force -Path $output | Out-Null
    # The companion uses CPU token classification and PDF processing.
    # Do not freeze unrelated training, plotting, or notebook packages.
    $excluded = @("scipy", "sklearn", "pandas", "matplotlib", "pytest", "IPython",
        "notebook", "tensorflow", "keras", "jax", "torchvision", "torchaudio",
        "cv2", "datasets", "accelerate") | ForEach-Object { "--exclude-module"; $_ }
    $kernelData = & $Python -B -c "import importlib.util,pathlib; s=importlib.util.find_spec('kernels'); print(pathlib.Path(s.origin).parent / '_internals' / 'python_depends.json' if s and s.origin else '')"
    if ($LASTEXITCODE -ne 0) { throw "Could not locate optional kernels resources." }
    $resourceArguments = @()
    if ($kernelData) {
        if (-not (Test-Path -LiteralPath $kernelData)) { throw "Missing kernels dependency table." }
        $resourceArguments = @("--add-data", "${kernelData};kernels/_internals")
    }
    $freezeArguments = @("-m", "PyInstaller", "--noconfirm", "--onedir", "--name", "TrustExtract",
        "--distpath", "$output\dist", "--workpath", "$output\work", "--specpath", $output,
        "--paths", "$root\local-ai\src", "--add-data",
        "$root\local-ai\src\trustextract_local\templates;trustextract_local\templates",
        "--collect-submodules", "uvicorn") + $excluded + $resourceArguments + @("$root\packaging\windows\launcher.py")
    Invoke-BuildCommand $Python $freezeArguments
    $web = Join-Path $output "dist\TrustExtract\web"
    if (Test-Path $web) { Remove-Item -LiteralPath $web -Recurse -Force }
    Copy-Item -LiteralPath "$root\frontend\dist" -Destination $web -Recurse
    # Use normalized absolute paths to keep deep dependency paths below
    # the Windows path limit when Inno Setup reads the bundle.
    $compilerScript = Join-Path $output "compile.iss"
    @("#define ProjectRoot `"$root`"", "#include `"$root\packaging\windows\TrustExtract.iss`"") |
        Set-Content -Encoding UTF8 $compilerScript
    Invoke-BuildCommand $ISCC @($compilerScript)
    $installer = Join-Path $root "release\TrustExtract-Setup.exe"
    $hash = (Get-FileHash -Algorithm SHA256 $installer).Hash
    Set-Content -Encoding ascii (Join-Path $root "release\SHA256SUMS.txt") "$hash  TrustExtract-Setup.exe"
    Copy-Item (Join-Path $PSScriptRoot "README-INSTALLATION.md") (Join-Path $root "release\README-INSTALLATION.md")
    Write-Host "Installer: $installer"
    Write-Host "SHA-256: $hash"
} finally {
    $env:PYTHONPATH = $previousPythonPath
    foreach ($name in $previousVite.Keys) { Set-Item "Env:$name" $previousVite[$name] }
    Pop-Location
}
