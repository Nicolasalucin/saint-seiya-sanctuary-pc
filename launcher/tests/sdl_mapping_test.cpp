// Prueba que las cadenas de mapeo que arma el launcher las acepta SDL de verdad, con un mando virtual (sin hardware):
//   1. por SDL_GameControllerAddMapping: reasignar la Cruz (a) a otro boton fisico y comprobar que se activa el nuevo y no el viejo;
//   2. por la variable SDL_GAMECONTROLLERCONFIG antes de iniciar SDL, que es como la recibe ps2run al lanzarse.
#define SDL_MAIN_HANDLED
#include <SDL.h>

#include <cstdio>
#include <cstdlib>
#include <string>

#include "../src/controls.h"
#include "../src/core.h"

using namespace launcher;

static int failures = 0;
#define CHECK(cond)                                                               \
    do {                                                                          \
        if (!(cond)) {                                                            \
            std::fprintf(stderr, "FALLA %s:%d: %s\n", __FILE__, __LINE__, #cond); \
            ++failures;                                                           \
        }                                                                         \
    } while (0)

static int attach_virtual() {
    SDL_VirtualJoystickDesc desc;
    SDL_zero(desc);
    desc.version = SDL_VIRTUAL_JOYSTICK_DESC_VERSION;
    desc.type = SDL_JOYSTICK_TYPE_GAMECONTROLLER;
    desc.naxes = 6;
    desc.nbuttons = 16;
    desc.name = "ss-launcher prueba";
    return SDL_JoystickAttachVirtualEx(&desc);
}

static std::string guid_of(int index) {
    char buf[64];
    SDL_JoystickGetGUIDString(SDL_JoystickGetDeviceGUID(index), buf, sizeof(buf));
    return buf;
}

// Un mapeo de partida explicito: cada boton de la consola en un boton fisico distinto (los gatillos, en los ejes 4 y 5).
static std::string base_mapping(const std::string &guid) {
    return guid + ",ss-launcher prueba,a:b0,b:b1,x:b2,y:b3,leftshoulder:b4,rightshoulder:b5,back:b6,start:b7,leftstick:b8,rightstick:b9,dpup:b10,dpdown:b11,dpleft:b12,dpright:b13,"
                  "lefttrigger:a4,righttrigger:a5,platform:" + std::string(SDL_GetPlatform()) + ",";
}

static void press(SDL_Joystick *js, int button, bool down) {
    SDL_JoystickSetVirtualButton(js, button, down ? 1 : 0);
    SDL_JoystickUpdate();
}

// Asignar una tecla a un boton se la quita al que la tenia (J es de fabrica la palanca derecha a la izquierda).
static void keys_conflicts() {
    Settings s;
    std::string msg;
    auto index = [](const char *name) {
        for (int i = 0; i < kActionCount; ++i)
            if (std::string(kActions[i].name) == name) return i;
        return -1;
    };
    const int cross = index("cross"), right_left = index("right_left");
    CHECK(cross >= 0 && right_left >= 0);
    const int j = SDL_SCANCODE_J;
    CHECK(assign_key(s, "", cross, j, false, msg));
    CHECK(s.keys["cross"] == "key " + std::to_string(j));
    CHECK(s.keys["right_left"] == "none");  // se la quito a la palanca derecha
    CHECK(msg.find("Palanca der. izquierda") != std::string::npos);
    CHECK(assign_key(s, "", cross, SDL_SCANCODE_SPACE, true, msg));  // "+" suma sin quitar las propias
    CHECK(scancodes_of(s.keys["cross"]).size() == 2);
    CHECK(!assign_key(s, "", cross, SDL_SCANCODE_F1, false, msg) && msg.find("F1") != std::string::npos);  // reservada
    CHECK(!assign_key(s, "", cross, 0, false, msg));
    restore_key(s, "", cross);
    CHECK(s.keys.count("cross") == 0);
    // Restaurar despues de jugar: keys.ini ya trae el cambio, asi que hay que anotar el valor de fabrica para reescribirlo
    restore_key(s, "cross = key 13", cross);
    CHECK(s.keys["cross"] == kActions[cross].default_keys);
    CHECK(display_keys(effective_keys(s, "cross = key 13", kActions[cross])) == "Space, Return, Keypad Enter" || display_keys(effective_keys(s, "cross = key 13", kActions[cross])).find("Space") == 0);
    s.keys.clear();
    // keys.ini del juego: lo vigente sale de ahi cuando el launcher no cambio nada
    CHECK(effective_keys(s, "cross = Enter", kActions[cross]) == "Enter");
    CHECK(display_keys("key 13, Space") == "J, Space");
}

int main() {
    keys_conflicts();
    SDL_SetHint(SDL_HINT_JOYSTICK_ALLOW_BACKGROUND_EVENTS, "1");
    if (SDL_Init(SDL_INIT_JOYSTICK | SDL_INIT_GAMECONTROLLER) != 0) {
        std::fprintf(stderr, "SDL_Init: %s\n", SDL_GetError());
        return 1;
    }
    int index = attach_virtual();
    CHECK(index >= 0);
    const std::string guid = guid_of(index);
    const std::string base = base_mapping(guid);
    // La Cruz (campo a) esta en b0 en la base; se la pasa al boton 14, y R2 (righttrigger) al boton 15.
    const std::string remapped = mapping_set(mapping_set(base, "a", "b14"), "righttrigger", "b15");
    CHECK(mapping_get(remapped, "a") == "b14");

    // 1. AddMapping
    CHECK(SDL_GameControllerAddMapping(remapped.c_str()) >= 0);
    CHECK(SDL_IsGameController(index));
    SDL_GameController *gc = SDL_GameControllerOpen(index);
    CHECK(gc != nullptr);
    if (gc) {
        SDL_Joystick *js = SDL_GameControllerGetJoystick(gc);
        press(js, 14, true);
        CHECK(SDL_GameControllerGetButton(gc, SDL_CONTROLLER_BUTTON_A) == 1);  // el boton nuevo activa la Cruz
        press(js, 14, false);
        press(js, 0, true);
        CHECK(SDL_GameControllerGetButton(gc, SDL_CONTROLLER_BUTTON_A) == 0);  // el viejo ya no
        press(js, 0, false);
        press(js, 1, true);
        CHECK(SDL_GameControllerGetButton(gc, SDL_CONTROLLER_BUTTON_B) == 1);  // los demas siguen igual (Circulo en b1)
        press(js, 1, false);
        press(js, 15, true);
        CHECK(SDL_GameControllerGetAxis(gc, SDL_CONTROLLER_AXIS_TRIGGERRIGHT) > 20000);  // un gatillo asignado a un boton
        press(js, 15, false);
        SDL_GameControllerClose(gc);
    }
    SDL_JoystickDetachVirtual(index);
    SDL_Quit();

    // 2. Por la variable de entorno, como ps2run: se arma la cadena de varias lineas y SDL la lee al iniciarse.
    Settings s;
    set_padmap(s, mapping_set(base, "a", "b14"));
    set_padmap(s, "ffffffffffffffffffffffffffffffff,Otro mando,a:b0,platform:" + std::string(SDL_GetPlatform()) + ",");
    const std::string env = pad_config_env(s);
#ifdef _WIN32
    _putenv_s("SDL_GAMECONTROLLERCONFIG", env.c_str());
#else
    setenv("SDL_GAMECONTROLLERCONFIG", env.c_str(), 1);
#endif
    CHECK(SDL_Init(SDL_INIT_JOYSTICK | SDL_INIT_GAMECONTROLLER) == 0);
    index = attach_virtual();
    CHECK(index >= 0 && guid_of(index) == guid);
    CHECK(SDL_IsGameController(index));
    gc = SDL_GameControllerOpen(index);
    CHECK(gc != nullptr);
    if (gc) {
        SDL_Joystick *js = SDL_GameControllerGetJoystick(gc);
        press(js, 14, true);
        CHECK(SDL_GameControllerGetButton(gc, SDL_CONTROLLER_BUTTON_A) == 1);
        press(js, 14, false);
        press(js, 0, true);
        CHECK(SDL_GameControllerGetButton(gc, SDL_CONTROLLER_BUTTON_A) == 0);
        SDL_GameControllerClose(gc);
    }
    SDL_JoystickDetachVirtual(index);
    SDL_Quit();

    if (failures) {
        std::fprintf(stderr, "%d fallas\n", failures);
        return 1;
    }
    std::puts("launcher sdl mapping: todo OK");
    return 0;
}
