---
name: verify-pcsx2
description: Cómo demostrar que algo funciona comparando el port contra PCSX2 (trazas, volcado de frames, hashes, entrada scriptada, PINE IPC, save states). Usar antes de declarar un bug arreglado, al agregar un override o al cambiar el renderer, el audio o la FPU.
---

# Verificar contra la referencia

Regla: **"compila" y "se ve bien" no son pruebas.** Una prueba se puede volver a correr y falla si el bug vuelve.

## Niveles de verificación (de más barato a más caro)
1. **Función aislada**: mismo input → mismo output que el intérprete/PCSX2 (registros y memoria).
2. **Traza**: secuencia de llamadas/direcciones durante N frames, comparada con una traza de PCSX2.
3. **Estado de memoria**: volcado de RAM en un frame dado vs PCSX2 en el mismo punto (save state).
4. **Frame**: hash del framebuffer tras entrada scriptada. Tolerancia definida por escrito si no es exacto.
5. **Jugado a mano**: solo como último paso, y se anota qué se probó.

## Herramientas
- **PINE IPC** de PCSX2 para leer memoria y controlar la emulación desde scripts (`tools/pcsx2/`).
- Save states de PCSX2 importables en Ghidra con ghidra-emotionengine-reloaded.
- Entrada scriptada: archivo de inputs por frame (`tests/inputs/*.txt`) que usan PCSX2 y el port.
- Golden data en `tests/golden/`: **solo hashes y números**, nunca capturas ni datos del juego.

## Al cerrar una tarea, escribí en STATUS.md
- Qué prueba la cubre (ruta y comando).
- Resultado antes y después.
- Si no hay prueba automatizable, por qué, y qué se probó a mano.
