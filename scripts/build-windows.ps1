# Compila el launcher y corre sus pruebas en Windows x86-64 (ctest + Python). ASCII a proposito (PowerShell 5.1).
#   powershell -ExecutionPolicy Bypass -File scripts\build-windows.ps1 [-Sdl2 <carpeta de SDL2>] [-BuildDir build\launcher] [-SkipPython]
# Necesita: cmake, ninja, un compilador C++17 (clang++ de llvm-mingw o g++ de MSYS2) y python. SDL2 se busca en -Sdl2,
# en $env:SDL2_DIR o en $env:CMAKE_PREFIX_PATH; sin SDL2 se compilan y prueban solo el nucleo y el lanzador de procesos.
param(
    [string]$Sdl2 = "",
    [string]$BuildDir = "build/launcher",
    [switch]$SkipPython
)
$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
Set-Location $repo

function Need([string]$name) {
    if (-not (Get-Command $name -ErrorAction SilentlyContinue)) { throw "Falta '$name' en el PATH (tools/setup/install-deps-windows.ps1 -Install)" }
}
Need cmake; Need ninja; Need python

Write-Host "== ImGui"
python tools/launcher/fetch_imgui.py
if ($LASTEXITCODE -ne 0) { throw "fetch_imgui.py fallo" }

$args = @('-S', 'launcher', '-B', $BuildDir, '-G', 'Ninja', '-DCMAKE_BUILD_TYPE=Release')
if ($Sdl2) { $args += "-DCMAKE_PREFIX_PATH=$Sdl2"; $args += '-DLAUNCHER_REQUIRE_SDL=ON' }
Write-Host "== configurar"
cmake @args
if ($LASTEXITCODE -ne 0) { throw "cmake (configurar) fallo" }
Write-Host "== compilar"
cmake --build $BuildDir
if ($LASTEXITCODE -ne 0) { throw "cmake (compilar) fallo" }
Write-Host "== ctest"
ctest --test-dir $BuildDir --output-on-failure
if ($LASTEXITCODE -ne 0) { throw "ctest fallo" }
if (-not $SkipPython) {
    Write-Host "== pruebas de Python"
    python -m unittest discover -s tests -p "test_*.py"
    if ($LASTEXITCODE -ne 0) { throw "las pruebas de Python fallaron" }
}
Write-Host "== OK"
