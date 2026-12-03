---
name: netcode-determinism
description: Checklist para hacer determinista la lógica de pelea y elegir netcode (rollback tipo GGPO vs delay/lockstep) para el online del port, con cross-play entre Windows, Linux, macOS y Android. Usar en la fase de online o al tocar la lógica de combate pensando en multijugador.
---

# Online para un juego de lucha 1v1

## 1. Determinismo primero
El mismo estado + los mismos inputs tienen que dar el mismo estado siguiente en todas las máquinas.
- **Float**: x86-64 y ARM64 pueden dar resultados distintos (FMA, orden de operaciones, flags del compilador).
  Compilá la lógica de juego con `-ffp-contract=off` y sin `-ffast-math`, y usá la misma emulación de FPU
  PS2 (truncado, clamping) en todas las plataformas.
- **Aleatoriedad**: localizá el RNG del juego y hacé que su semilla salga del estado sincronizado.
- **Tiempo**: la lógica avanza por frame de simulación, nunca por reloj real ni por el framerate del render.
- **Fuera de la simulación**: audio, partículas puramente visuales y UI no pueden afectar el estado.
- **Prueba**: dos instancias con el mismo archivo de inputs deben dar el mismo hash de estado en cada frame,
  en las cuatro plataformas. Esto va en CI.

## 2. Estado serializable
- Identificá la región de RAM que define una pelea (posiciones, vida, cosmos, animaciones, RNG).
- Guardar y cargar ese estado tiene que ser rápido (rollback necesita varias veces por frame).

## 3. Elegir netcode
- **Rollback (GGPO o GekkoNet)**: el estándar para juegos de lucha. Exige guardar/cargar estado y re-simular
  varios frames en menos de 16 ms.
- **Delay/lockstep**: más simple (es lo que usa el recomp de BT4), pero con latencia alta se siente mal.
- Recomendación: lockstep como primer prototipo para validar el determinismo, y rollback como objetivo.

## 4. Infraestructura
- Matchmaking y salas con un servidor liviano; relay para cuando falle NAT traversal.
- Versión del build y hash del ejecutable en el handshake: si no coinciden, no se juega (desincroniza seguro).
- Detección de desync: intercambiar hashes de estado cada N frames y registrar el primer frame distinto.
