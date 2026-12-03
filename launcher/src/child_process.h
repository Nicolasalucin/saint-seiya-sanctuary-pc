// Lanza un programa en segundo plano y junta su salida (stdout y stderr juntos) para mostrarla en la interfaz.
#pragma once

#include <memory>
#include <string>
#include <vector>

#include "core.h"

namespace launcher {

class Process {
public:
    Process();
    ~Process();
    // Devuelve "" si arranco, o el texto del error.
    std::string start(const Command &c);
    bool running();
    int exit_code() const { return exit_code_; }  // valido cuando running() es false tras un start correcto
    void stop();                                  // termina el proceso (y espera)
    // Lineas nuevas desde la ultima llamada.
    std::vector<std::string> take_lines();

private:
    struct Impl;
    std::unique_ptr<Impl> impl_;
    int exit_code_ = -1;
};

}  // namespace launcher
