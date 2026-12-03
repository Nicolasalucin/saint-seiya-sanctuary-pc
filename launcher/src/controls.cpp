#include "controls.h"

#include <SDL.h>

#include <cctype>
#include <cstdlib>

namespace launcher {

namespace {

std::string trim(const std::string &s) {
    size_t a = 0, b = s.size();
    while (a < b && std::isspace(static_cast<unsigned char>(s[a]))) ++a;
    while (b > a && std::isspace(static_cast<unsigned char>(s[b - 1]))) --b;
    return s.substr(a, b - a);
}

std::vector<std::string> tokens(const std::string &list) {
    std::vector<std::string> out;
    size_t pos = 0;
    for (;;) {
        const size_t next = list.find(',', pos);
        const std::string t = trim(list.substr(pos, next == std::string::npos ? std::string::npos : next - pos));
        if (!t.empty() && t != "none") out.push_back(t);
        if (next == std::string::npos) break;
        pos = next + 1;
    }
    return out;
}

// Los nombres alternativos que acepta keys.ini de ps2run (host/keymap.cpp) y que SDL llama distinto.
int alias(const std::string &t) {
    std::string k;
    for (unsigned char c : t)
        if (std::isalnum(c)) k += static_cast<char>(std::tolower(c));
    if (k == "enter") return SDL_SCANCODE_RETURN;
    if (k == "esc") return SDL_SCANCODE_ESCAPE;
    if (k == "ctrl" || k == "control" || k == "lctrl") return SDL_SCANCODE_LCTRL;
    if (k == "rctrl") return SDL_SCANCODE_RCTRL;
    if (k == "shift" || k == "lshift") return SDL_SCANCODE_LSHIFT;
    if (k == "rshift") return SDL_SCANCODE_RSHIFT;
    if (k == "alt" || k == "lalt") return SDL_SCANCODE_LALT;
    if (k == "ralt") return SDL_SCANCODE_RALT;
    if (k == "keypadenter" || k == "kpenter" || k == "numenter" || k == "numpadenter") return SDL_SCANCODE_KP_ENTER;
    if (k == "del") return SDL_SCANCODE_DELETE;
    if (k == "ins") return SDL_SCANCODE_INSERT;
    if (k == "pgup") return SDL_SCANCODE_PAGEUP;
    if (k == "pgdn") return SDL_SCANCODE_PAGEDOWN;
    if (k == "caps") return SDL_SCANCODE_CAPSLOCK;
    return SDL_SCANCODE_UNKNOWN;
}

int scancode_of_token(const std::string &t) {
    if (t.rfind("key ", 0) == 0) {
        const int n = std::atoi(t.c_str() + 4);
        return n > 0 && n < SDL_NUM_SCANCODES ? n : 0;
    }
    int sc = alias(t);
    if (sc == SDL_SCANCODE_UNKNOWN) sc = SDL_GetScancodeFromName(t.c_str());
    return sc == SDL_SCANCODE_UNKNOWN ? 0 : sc;
}

std::string join(const std::vector<std::string> &v) {
    std::string out;
    for (size_t i = 0; i < v.size(); ++i) out += (i ? ", " : "") + v[i];
    return out.empty() ? "none" : out;
}

}  // namespace

std::string key_token(int scancode) { return "key " + std::to_string(scancode); }

std::vector<int> scancodes_of(const std::string &list) {
    std::vector<int> out;
    for (const auto &t : tokens(list))
        if (const int sc = scancode_of_token(t)) out.push_back(sc);
    return out;
}

std::string display_keys(const std::string &list) {
    std::vector<std::string> shown;
    for (const auto &t : tokens(list)) {
        const int sc = t.rfind("key ", 0) == 0 ? scancode_of_token(t) : 0;
        const char *name = sc ? SDL_GetScancodeName(static_cast<SDL_Scancode>(sc)) : nullptr;
        shown.push_back(name && *name ? name : t);
    }
    return shown.empty() ? "ninguna" : join(shown);
}

bool is_reserved_key(int sc) {
    return sc == SDL_SCANCODE_F1 || sc == SDL_SCANCODE_F2 || sc == SDL_SCANCODE_F5 || sc == SDL_SCANCODE_F8 || sc == SDL_SCANCODE_F9 || sc == SDL_SCANCODE_F11;
}

std::string effective_keys(const Settings &s, const std::string &keys_ini_text, const ControlAction &a) {
    auto it = s.keys.find(a.name);
    if (it != s.keys.end()) return it->second;
    const std::string file = keys_ini_value(keys_ini_text, a.name);
    return file.empty() ? a.default_keys : file;
}

bool assign_key(Settings &s, const std::string &keys_ini_text, int index, int scancode, bool add, std::string &message) {
    if (index < 0 || index >= kActionCount) return false;
    const char *name = SDL_GetScancodeName(static_cast<SDL_Scancode>(scancode));
    const std::string key_name = name && *name ? name : key_token(scancode);
    if (scancode <= 0 || scancode >= SDL_NUM_SCANCODES) {
        message = "Tecla no valida";
        return false;
    }
    if (is_reserved_key(scancode)) {
        message = key_name + " es del programa (F1 menu rapido, F2 aspecto, F5/F8 guardado rapido, F9 informe, F11 pantalla completa): elegi otra";
        return false;
    }
    std::string note;
    // Se la quita a las demas acciones que la tengan (una tecla, un boton).
    for (int i = 0; i < kActionCount; ++i) {
        if (i == index) continue;
        const std::string current = effective_keys(s, keys_ini_text, kActions[i]);
        std::vector<std::string> keep;
        bool had = false;
        for (const auto &t : tokens(current)) {
            if (scancode_of_token(t) == scancode) had = true;
            else keep.push_back(t);
        }
        if (had) {
            s.keys[kActions[i].name] = join(keep);
            note += std::string(note.empty() ? "" : ", ") + kActions[i].label;
        }
    }
    std::vector<std::string> mine;
    if (add)
        for (const auto &t : tokens(effective_keys(s, keys_ini_text, kActions[index])))
            if (scancode_of_token(t) != scancode) mine.push_back(t);
    mine.push_back(key_token(scancode));
    s.keys[kActions[index].name] = join(mine);
    message = std::string(kActions[index].label) + ": " + key_name + (note.empty() ? "" : " (se la quite a: " + note + ")");
    return true;
}

void restore_key(Settings &s, const std::string &keys_ini_text, int index) {
    if (index < 0 || index >= kActionCount) return;
    if (keys_ini_value(keys_ini_text, kActions[index].name).empty()) s.keys.erase(kActions[index].name);
    else s.keys[kActions[index].name] = kActions[index].default_keys;
}

}  // namespace launcher
