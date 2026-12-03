// Prueba del lanzador de procesos con Python (el mismo que usa el asistente de la ISO): salida por lineas, codigo de salida, error y parada.
#include <chrono>
#include <cstdio>
#include <string>
#include <thread>
#include <vector>

#include "../src/child_process.h"

using namespace launcher;

static int failures = 0;
#define CHECK(cond)                                                               \
    do {                                                                          \
        if (!(cond)) {                                                            \
            std::fprintf(stderr, "FALLA %s:%d: %s\n", __FILE__, __LINE__, #cond); \
            ++failures;                                                           \
        }                                                                         \
    } while (0)

static std::vector<std::string> run_to_end(Process &p, int timeout_ms) {
    std::vector<std::string> all;
    for (int waited = 0; waited < timeout_ms; waited += 20) {
        for (auto &l : p.take_lines()) all.push_back(l);
        if (!p.running()) break;
        std::this_thread::sleep_for(std::chrono::milliseconds(20));
    }
    std::this_thread::sleep_for(std::chrono::milliseconds(100));  // deja que el hilo lector vacie la tuberia
    for (auto &l : p.take_lines()) all.push_back(l);
    return all;
}

int main(int argc, char **argv) {
    const std::string python = argc > 1 ? argv[1] : "python";

    {  // salida de stdout y stderr, por lineas, y codigo de salida
        Process p;
        Command c{python, {"-c", "import sys; print('uno'); print('dos', file=sys.stderr); sys.exit(3)"}, ""};
        CHECK(p.start(c).empty());
        auto lines = run_to_end(p, 10000);
        CHECK(!p.running());
        CHECK(p.exit_code() == 3);
        CHECK(lines.size() == 2);
        bool uno = false, dos = false;
        for (auto &l : lines) {
            uno |= l == "uno";
            dos |= l == "dos";
        }
        CHECK(uno && dos);
    }
    {  // la entrada del hijo es NUL (fin de archivo ya): leerla no se cuelga ni falla; antes un hijo sin entrada valida rompia sha256sum
        Process p;
        Command c{python, {"-c", "import sys; d = sys.stdin.read(); print('stdin=' + repr(d))"}, ""};
        CHECK(p.start(c).empty());
        auto lines = run_to_end(p, 10000);
        CHECK(p.exit_code() == 0 && lines.size() == 1 && lines[0] == "stdin=''");
    }
    {  // las variables de la orden llegan al hijo y pisan las del entorno; las demas se conservan
        Process p;
        Command c{python, {"-c", "import os; print(os.environ.get('SS_T_NUEVA')); print(os.environ.get('PATH') is not None)"}, ""};
        c.env.emplace_back("SS_T_NUEVA", "valor con espacios\nsegunda linea");
        CHECK(p.start(c).empty());
        auto lines = run_to_end(p, 10000);
        CHECK(lines.size() == 3 && lines[0] == "valor con espacios" && lines[1] == "segunda linea" && lines[2] == "True");
    }
    {  // un ejecutable que no existe da un error legible
        Process p;
        CHECK(!p.start(Command{"no_existe_ss_launcher_xyz", {}, ""}).empty());
        CHECK(!p.running());
    }
    {  // un argumento con espacios y comillas llega entero
        Process p;
        Command c{python, {"-c", "import sys; print(sys.argv[1])", "a b \"c\""}, ""};
        CHECK(p.start(c).empty());
        auto lines = run_to_end(p, 10000);
        CHECK(lines.size() == 1 && lines[0] == "a b \"c\"");
    }
    {  // stop() termina un proceso largo
        Process p;
        CHECK(p.start(Command{python, {"-c", "import time; time.sleep(60)"}, ""}).empty());
        CHECK(p.running());
        p.stop();
        CHECK(!p.running());
    }
    if (failures) {
        std::fprintf(stderr, "%d fallas\n", failures);
        return 1;
    }
    std::puts("launcher process: todo OK");
    return 0;
}
