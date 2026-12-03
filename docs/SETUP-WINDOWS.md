# Instalación del entorno en Windows

> **Solo para jugar:** alcanza con Git, Python 3, CMake, Ninja y llvm-mingw (comandos en `README.md`). Lo de abajo es el entorno de
> desarrollo, y su script **no** instala llvm-mingw ni Python.

Todos los comandos son para PowerShell, parado en la raíz del repo. Solo el paso 1 pide permisos de administrador (UAC),
por las Build Tools de Visual Studio. Después de cada bloque que cambie variables o el PATH, cerrá y abrí la terminal.

## 1. Herramientas de winget (Git, CMake, Ninja, MSVC Build Tools, Vulkan SDK, JDK 25, PCSX2, Node)
Primero mirá qué haría (no instala nada):
```powershell
powershell -ExecutionPolicy Bypass -File tools\setup\install-deps-windows.ps1
```
Después instalá lo que falte (descarga varios GB; las Build Tools con C++ son lo más pesado):
```powershell
powershell -ExecutionPolicy Bypass -File tools\setup\install-deps-windows.ps1 -Install
```
Cerrá y abrí la terminal.

## 2. Ghidra 12.1.4 y la extensión del R5900
La extensión se compila para una versión exacta de Ghidra: usá 12.1.4 con la extensión 12.1.4 (release v2.1.39).
```powershell
New-Item -ItemType Directory -Force C:\Tools, "$env:TEMP\ghidra-dl" | Out-Null
Invoke-WebRequest -UseBasicParsing -OutFile "$env:TEMP\ghidra-dl\ghidra.zip" "https://github.com/NationalSecurityAgency/ghidra/releases/download/Ghidra_12.1.4_build/ghidra_12.1.4_PUBLIC_20260921.zip"
Expand-Archive "$env:TEMP\ghidra-dl\ghidra.zip" -DestinationPath C:\Tools

Invoke-WebRequest -UseBasicParsing -OutFile "$env:TEMP\ghidra-dl\ee.zip" "https://github.com/chaoticgd/ghidra-emotionengine-reloaded/releases/download/v2.1.39/ghidra_12.1.4_PUBLIC_20261029_ghidra-emotionengine-reloaded.zip"
Expand-Archive "$env:TEMP\ghidra-dl\ee.zip" -DestinationPath "C:\Tools\ghidra_12.1.4_PUBLIC\Ghidra\Extensions"

[Environment]::SetEnvironmentVariable('GHIDRA_INSTALL_DIR', 'C:\Tools\ghidra_12.1.4_PUBLIC', 'User')
```
Cerrá y abrí la terminal. La primera vez que abras Ghidra con interfaz, confirmá en `File > Install Extensions` que
`ghidra-emotionengine-reloaded` está tildada.

**ghidra-ps2sdk:** no pude encontrar su repositorio por búsqueda, así que no hay comando verificado. No bloquea la Fase 0:
las librerías SCE y CRI se identifican por cadenas y firmas. Cuando tengas el enlace, se agrega acá.

## 3. Variables opcionales
```powershell
# Solo si PCSX2 quedó en una carpeta que doctor.py no encuentra:
[Environment]::SetEnvironmentVariable('PCSX2_DIR', 'C:\ruta\a\PCSX2', 'User')
```

## 4. MCP de REA (opcional, necesita Node del paso 1)
```powershell
npx rea-agents@latest setup --client claude_code
```

## 5. WSL2 con Ubuntu 22.04 (opcional; PowerShell como administrador, pide reiniciar)
```powershell
wsl --install -d Ubuntu-22.04
```

## 6. Comprobar
```powershell
python tools\setup\doctor.py
```
Tiene que decir "todo lo obligatorio está listo". Si algo figura como FALTA, el detalle dice qué.
