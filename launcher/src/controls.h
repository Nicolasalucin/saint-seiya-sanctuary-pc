// Controles que necesitan SDL: nombres de teclas, deteccion de conflictos y asignacion. La parte de texto (keys.ini, mapeos) esta en core.
#pragma once

#include <string>
#include <vector>

#include "core.h"

namespace launcher {

// "key 44" (como lo escribe el menu rapido de ps2run: la tecla por su numero de SDL; no depende del idioma del teclado).
std::string key_token(int scancode);
// Las teclas de una lista de keys.ini ("Space, Enter" o "key 44") como numeros de SDL; lo que no es una tecla (botones del raton) se ignora.
std::vector<int> scancodes_of(const std::string &list);
// La lista para mostrar: cada tecla con su nombre ("Space, Return"); lo que no se reconoce queda como esta.
std::string display_keys(const std::string &list);
// Teclas que son del programa (F1, F2, F5, F8, F9, F11) y no se pueden dar al juego.
bool is_reserved_key(int scancode);
// Las teclas vigentes de una accion: lo que cambio el launcher, si no la linea de keys.ini del juego, si no las de fabrica.
std::string effective_keys(const Settings &s, const std::string &keys_ini_text, const ControlAction &a);
// Da `scancode` a la accion `index` (reemplaza sus teclas, o las suma si `add`) y se la quita a las demas que la tuvieran.
// Devuelve un texto para el usuario; false si la tecla no se puede usar.
bool assign_key(Settings &s, const std::string &keys_ini_text, int index, int scancode, bool add, std::string &message);
// Vuelve una accion a las teclas de fabrica. Si el keys.ini del juego ya tiene una linea para ella (porque el launcher la escribio al jugar),
// se anota el valor de fabrica para que el proximo "Jugar" lo escriba; si no, basta con quitar el cambio.
void restore_key(Settings &s, const std::string &keys_ini_text, int index);

}  // namespace launcher
