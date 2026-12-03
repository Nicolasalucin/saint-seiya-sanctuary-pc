// Pruebas del nucleo del launcher, sin datos del juego: comillas, linea de comandos, ajustes, perfiles, teclas, mapeos de mando y comprobaciones.
#include <cstdio>
#include <cstdlib>
#include <filesystem>
#include <fstream>

#include "../src/core.h"

using namespace launcher;
namespace fs = std::filesystem;

#ifdef _WIN32
#define ROOT "C:"  // una ruta absoluta de Windows lleva letra de unidad
#else
#define ROOT ""
#endif

static int failures = 0;
#define CHECK(cond)                                                               \
    do {                                                                          \
        if (!(cond)) {                                                            \
            std::fprintf(stderr, "FALLA %s:%d: %s\n", __FILE__, __LINE__, #cond); \
            ++failures;                                                           \
        }                                                                         \
    } while (0)

static bool has(const std::vector<std::string> &v, const std::string &x) {
    for (const auto &e : v)
        if (e == x) return true;
    return false;
}
static std::string after(const std::vector<std::string> &v, const std::string &key) {
    for (size_t i = 0; i + 1 < v.size(); ++i)
        if (v[i] == key) return v[i + 1];
    return "<falta>";
}
static std::string env_of(const Command &c, const std::string &name) {
    for (const auto &e : c.env)
        if (e.first == name) return e.second;
    return "<falta>";
}
static void touch(const fs::path &p) {
    fs::create_directories(p.parent_path());
    std::ofstream(p.string(), std::ios::binary).put('x');
}

int main() {
    // comillas de Windows (CommandLineToArgvW)
    CHECK(quote_windows("abc") == "abc");
    CHECK(quote_windows("") == "\"\"");
    CHECK(quote_windows("C:\\Program Files\\x") == "\"C:\\Program Files\\x\"");
    CHECK(quote_windows("a\"b") == "\"a\\\"b\"");
    CHECK(quote_windows("dir with space\\") == "\"dir with space\\\\\"");
    // comillas POSIX
    CHECK(quote_posix("abc/def.iso") == "abc/def.iso");
    CHECK(quote_posix("a b") == "'a b'");
    CHECK(quote_posix("it's") == "'it'\\''s'");
    CHECK(quote_posix("") == "''");
    // rutas de Git Bash
    CHECK(to_bash_path("C:/Users/x y/z") == "/c/Users/x y/z");
    CHECK(to_bash_path("D:\\juegos\\a.iso") == "/d/juegos/a.iso");
    CHECK(to_bash_path("/ya/posix") == "/ya/posix");
    CHECK(to_bash_path("relativa/ruta") == "relativa/ruta");

    Settings s;
    s.ps2run = ROOT "/rt/build-sse42/ps2run.exe";
    s.elf = ROOT "/repo/extracted/SLES_532.01";
    s.iso = ROOT "/iso/saint seiya.iso";
    s.game_dir = ROOT "/rt/games/saintseiya";
    s.memcard = ROOT "/repo/saves/memcard.ps2";

    Command c = play_command(s);
    CHECK(c.exe == s.ps2run);
    CHECK(c.cwd == ROOT "/rt/build-sse42");
    CHECK(c.args[0] == s.elf);
    CHECK(after(c.args, "--mode") == "normal");
    CHECK(after(c.args, "--fps") == "native");
    CHECK(has(c.args, "--window") && !has(c.args, "--fullscreen"));
    CHECK(!has(c.args, "--language") && !has(c.args, "--widescreen"));
    CHECK(after(c.args, "--disc") == s.iso);  // la ruta con espacio va como UN argumento
    CHECK(c.env.empty());                     // sin mandos reasignados no se toca el entorno

    s.mode = 1;
    s.fps = 6;
    s.language = 4;
    s.fullscreen = true;
    s.widescreen = true;
    c = play_command(s);
    CHECK(after(c.args, "--mode") == "fast");
    CHECK(after(c.args, "--fps") == "unlimited");
    CHECK(after(c.args, "--language") == "es");
    CHECK(has(c.args, "--fullscreen") && !has(c.args, "--window") && has(c.args, "--widescreen"));

    // resolucion interna y audio HD: por defecto no se pasan; si se piden, llegan como --res-scale N (N = 2, 3, 4) y --audio-hd
    CHECK(!has(play_command(s).args, "--res-scale") && !has(play_command(s).args, "--audio-hd"));
    CHECK(has(play_command(s).args, "--fps-counter"));  // el contador viene encendido
    {
        Settings h = s;
        h.fps_counter = false;
        CHECK(!has(play_command(h).args, "--fps-counter"));
    }
    // nitidez y texturas: apagadas por defecto; las carpetas salen de la de la memory card
    CHECK(!has(play_command(s).args, "--sharp-upscale") && !has(play_command(s).args, "--dump-textures") && !has(play_command(s).args, "--load-textures"));
    {
        Settings h = s;
        h.sharp_upscale = h.dump_textures = h.load_textures = true;
        const auto args = play_command(h).args;
        CHECK(has(args, "--sharp-upscale") && after(args, "--dump-textures").find("/textures") != std::string::npos && after(args, "--load-textures") == after(args, "--dump-textures"));
    }
    // FPS suavizados: apagados por defecto; marcado, viaja --smooth-fps junto al tope de FPS
    CHECK(!has(play_command(s).args, "--smooth-fps"));
    {
        Settings h = s;
        h.smooth_fps = true;
        h.fps = 2;
        const auto args = play_command(h).args;
        CHECK(has(args, "--smooth-fps") && after(args, "--fps") == "60");
        CHECK(!has(args, "--smooth-blend"));
    }
    for (int i = 1; i < kResScaleCount; ++i) {
        Settings h = s;
        h.res_scale = i;
        h.audio_hd = true;
        CHECK(after(play_command(h).args, "--res-scale") == std::to_string(i + 1) && has(play_command(h).args, "--audio-hd"));
    }
    {
        Settings h = s;
        h.res_scale = 9;  // fuera de rango: no se pasa
        CHECK(!has(play_command(h).args, "--res-scale"));
    }
    // todos los valores de FPS y de modo llegan tal cual a ps2run
    for (int i = 0; i < kFpsCount; ++i) {
        s.fps = i;
        CHECK(after(play_command(s).args, "--fps") == kFps[i]);
    }
    s.mode = 99;  // un indice fuera de rango cae al valor por defecto
    s.fps = -3;
    c = play_command(s);
    CHECK(after(c.args, "--mode") == "normal" && after(c.args, "--fps") == "native");
    s.mode = 0;
    s.fps = 0;

    // perfiles
    const auto builtins = builtin_profiles();
    CHECK(builtins.size() == 4);
    Settings p = s;
    apply_profile(p, profile_from(p, "Competitivo"));
    CHECK(p.mode == 0 && p.fullscreen && p.profile == "Competitivo");
    apply_profile(p, profile_from(p, "Rápido (PC modesta)"));
    CHECK(p.mode == 1 && !p.fullscreen);
    CHECK(valid_profile_name("Mi perfil_2") && !valid_profile_name("") && !valid_profile_name(" x") && !valid_profile_name("a=b") && !valid_profile_name("a.b") &&
          !valid_profile_name(std::string(33, 'a')) && !valid_profile_name("ñandú"));
    p.mode = 1;
    p.fps = 2;
    p.language = 3;
    p.fullscreen = true;
    p.widescreen = true;
    CHECK(save_user_profile(p, "Torneo"));
    CHECK(!save_user_profile(p, "competitivo"));  // el nombre de uno de fabrica, aunque cambien las mayusculas
    CHECK(!save_user_profile(p, "no vale="));
    CHECK(p.profiles.size() == 1 && p.profile == "Torneo");
    p.mode = 0;
    p.fps = 0;
    apply_profile(p, profile_from(p, "Torneo"));
    CHECK(p.mode == 1 && p.fps == 2 && p.language == 3 && p.fullscreen && p.widescreen);
    CHECK(save_user_profile(p, "Torneo") && p.profiles.size() == 1);  // reemplaza, no duplica
    CHECK(delete_user_profile(p, "Torneo") && p.profiles.empty() && p.profile.empty());
    CHECK(!delete_user_profile(p, "Torneo"));

    // keys.ini: cambia solo lo pedido, conserva comentarios y el resto, agrega lo que falta, respeta CRLF
    const std::string ini = "# comentario\ncross     = Space, Enter\n\nsquare = Left Mouse\nlook = sharp\n";
    const std::string merged = merge_keys_ini(ini, {{"cross", "key 29"}, {"l1", "key 4"}});
    CHECK(merged == "# comentario\ncross = key 29\n\nsquare = Left Mouse\nlook = sharp\nl1 = key 4\n");
    CHECK(keys_ini_value(merged, "cross") == "key 29" && keys_ini_value(merged, "look") == "sharp" && keys_ini_value(merged, "r2").empty());
    CHECK(keys_ini_value("# cross = x\n", "cross").empty());  // una linea comentada no cuenta
    CHECK(merge_keys_ini("a = 1\r\nb = 2\r\n", {{"b", "9"}}) == "a = 1\r\nb = 9\r\n");
    CHECK(merge_keys_ini("", {{"cross", "key 4"}}) == "cross = key 4\n");
    CHECK(merge_keys_ini("cross = a\ncross = b\n", {{"cross", "z"}}) == "cross = z\ncross = b\n");  // solo la primera
    CHECK(merge_keys_ini(merged, {{"cross", "key 29"}}) == merged);                                // aplicar dos veces da lo mismo

    // mapeos de SDL
    const std::string base = "03000000,Pad de prueba,a:b0,b:b1,x:b2,y:b3,dpup:h0.1,platform:Windows,";
    CHECK(mapping_guid(base) == "03000000");
    CHECK(mapping_get(base, "a") == "b0" && mapping_get(base, "dpup") == "h0.1" && mapping_get(base, "lefttrigger").empty());
    CHECK(mapping_get(base, "03000000").empty());  // el guid y el nombre no son campos
    const std::string swapped = mapping_set(mapping_set(base, "a", "b7"), "b", "b0");
    CHECK(mapping_get(swapped, "a") == "b7" && mapping_get(swapped, "b") == "b0" && mapping_get(swapped, "x") == "b2");
    CHECK(swapped.substr(swapped.size() - 17) == "platform:Windows,");  // platform queda al final y la cadena termina en coma
    CHECK(mapping_get(mapping_set(base, "righttrigger", "a5"), "righttrigger") == "a5");
    CHECK(mapping_get(mapping_set(base, "x", ""), "x").empty() && mapping_get(mapping_set(base, "x", ""), "y") == "b3");
    CHECK(mapping_set("sin-comas", "a", "b1") == "sin-comas");
    Settings m = s;
    CHECK(pad_config_env(m).empty());
    set_padmap(m, swapped);
    set_padmap(m, mapping_set(swapped, "a", "b9"));  // mismo guid: reemplaza
    set_padmap(m, "otroguid,Otro,a:b0,");
    CHECK(m.padmaps.size() == 2 && mapping_get(m.padmaps[0], "a") == "b9");
    c = play_command(m);
    CHECK(env_of(c, "SDL_GAMECONTROLLERCONFIG") == pad_config_env(m));
    CHECK(env_of(c, "SDL_GAMECONTROLLERCONFIG").find('\n') != std::string::npos);

    // ajustes: ida y vuelta de todo, desconocidos, fuera de rango y salto de linea
    const std::string path = (fs::temp_directory_path() / "launcher_core_test.ini").string();
    Settings a = s;
    a.mode = 1;
    a.fps = 3;
    a.language = 2;
    a.fullscreen = true;
    a.widescreen = true;
    a.bash = ROOT "/git/bin/bash.exe";
    a.profile = "Torneo";
    a.res_scale = 2;
    a.audio_hd = true;
    a.sharp_upscale = true;
    a.load_textures = true;
    a.smooth_fps = true;
    a.fps_counter = false;
    a.profiles = {Profile{"Torneo", 1, 2, 3, true, false, 0, false}, Profile{"Casa", 0, 6, 0, false, true, 3, true}};
    a.keys = {{"cross", "key 29, key 40"}, {"l1", "key 4"}};
    a.padmaps = {swapped, "otroguid,Otro,a:b0,"};
    CHECK(save_settings(path, a));
    Settings b;
    CHECK(load_settings(path, b));
    CHECK(b.iso == a.iso && b.ps2run == a.ps2run && b.mode == 1 && b.fps == 3 && b.language == 2 && b.fullscreen && b.widescreen);
    CHECK(b.sharp_upscale && b.load_textures && !b.dump_textures && !b.fps_counter);
    CHECK(b.smooth_fps);
    CHECK(b.res_scale == 2 && b.audio_hd && b.profiles[1].res_scale == 3 && b.profiles[1].audio_hd);
    CHECK(b.bash == a.bash && b.profile == "Torneo" && b.keys == a.keys && b.padmaps == a.padmaps);
    CHECK(b.profiles.size() == 2 && b.profiles[0].name == "Torneo" && b.profiles[0].fps == 2 && b.profiles[0].fullscreen && b.profiles[1].name == "Casa" && b.profiles[1].widescreen);
    {
        std::ofstream f(path, std::ios::trunc);
        f << "profile.Viejo=1,2,3,1,0\nres_scale=9\nmode=7\nfps=abc\nlanguage=99\nclave_rara=1\npython=\nkey.no_existe=key 4\nkey.cross=\nprofile.Mal=9,9,9,1,1\nprofile.Competitivo=0,0,0,1,0\npadmap=sin-coma\n";
    }
    Settings d;
    CHECK(load_settings(path, d));
    CHECK(d.mode == 0 && d.fps == 0 && d.language == 0 && d.python == "python");
    CHECK(d.keys.empty() && d.padmaps.empty() && d.res_scale == 0 && !d.audio_hd);  // nada de lo invalido entra
    CHECK(d.profiles.size() == 1 && d.profiles[0].name == "Viejo" && d.profiles[0].res_scale == 0 && !d.profiles[0].audio_hd);  // un perfil de antes (5 campos) se lee
    Settings bad = a;
    bad.iso = "x\ny";
    CHECK(!save_settings(path, bad));
    bad = a;
    bad.keys["no_existe"] = "key 4";
    CHECK(!save_settings(path, bad));
    bad = a;
    bad.profiles[0].name = "mal=nombre";
    CHECK(!save_settings(path, bad));
    CHECK(!load_settings((fs::temp_directory_path() / "no_existe_launcher.ini").string(), d));
    fs::remove(path);

    // comprobaciones: con rutas que no existen, todo falta
    Readiness r = check(s);
    CHECK(!r.can_play && !r.can_extract && !r.can_prepare && !r.elf_extracted && !r.runtime_ready && !r.game_ready);
    CHECK(r.play_problems.size() >= 4);

    // y con archivos de verdad, se puede jugar, extraer y preparar
    const fs::path dir = fs::temp_directory_path() / "launcher_core_test_dir";
    fs::remove_all(dir);
    for (const char *f : {"rt/build-sse42/ps2run.exe", "elf", "disc.iso", "repo/tools/iso/extract.py", "repo/tools/run/prepare-game.sh", "rt/scripts/port.sh", "rt/games/saintseiya/entries.txt"})
        touch(dir / f);
    Settings ok;
    ok.ps2run = (dir / "rt/build-sse42/ps2run.exe").generic_string();
    ok.elf = (dir / "elf").generic_string();
    ok.iso = (dir / "disc.iso").generic_string();
    ok.runtime_dir = (dir / "rt").generic_string();
    ok.game_dir = (dir / "rt/games/saintseiya").generic_string();
    ok.memcard = (dir / "card.ps2").generic_string();
    ok.repo_dir = (dir / "repo").generic_string();
    ok.bash = (dir / "elf").generic_string();  // cualquier archivo que exista hace de "bash" para esta prueba
    r = check(ok);
    CHECK(r.can_play && r.can_extract && r.elf_extracted && r.runtime_ready && r.game_ready && r.play_problems.empty());
    CHECK(r.can_prepare && r.prepare_problems.empty());
    Command v = verify_command(ok), x = extract_command(ok);
    CHECK(v.args.size() == 3 && after(v.args, "--iso") == ok.iso && v.cwd == ok.repo_dir);
    CHECK(x.args[0].find("extract.py") != std::string::npos && after(x.args, "--iso") == ok.iso);
    // la orden de preparar: bash, el script, y las dos variables en forma de Git Bash
    Command pr = prepare_command(ok);
    CHECK(pr.exe == ok.bash && pr.args.size() == 1 && pr.args[0].find("prepare-game.sh") != std::string::npos && pr.cwd == ok.repo_dir);
    CHECK(env_of(pr, "SS_ISO") == to_bash_path(ok.iso) && env_of(pr, "SS_ROOT") == to_bash_path(ok.runtime_dir));
    // sin la carpeta preparada del juego no se puede jugar, y el motivo lo dice
    fs::remove(dir / "rt/games/saintseiya/entries.txt");
    r = check(ok);
    CHECK(!r.can_play && !r.game_ready && r.play_problems.size() == 1);
    // autodetect: elige el build que exista y la carpeta del juego
    Settings au;
    au.runtime_dir = ok.runtime_dir;
    autodetect_paths(au);
    CHECK(au.ps2run == ok.ps2run && au.game_dir == ok.game_dir);
    fs::remove(dir / "rt/build-sse42/ps2run.exe");
    touch(dir / "rt/build/native-saintseiya/ps2run.exe");
    Settings au2;
    au2.runtime_dir = ok.runtime_dir;
    autodetect_paths(au2);
    CHECK(au2.ps2run == (dir / "rt/build/native-saintseiya/ps2run.exe").generic_string());
    // keys.ini del juego: se crea, se fusiona y aplicar dos veces no cambia nada
    Settings ks = ok;
    ks.keys = {{"cross", "key 29"}};
    std::string msg;
    CHECK(apply_keys_file(ks, msg));
    const std::string keys_path = (dir / "keys.ini").generic_string();  // junto a la memory card
    CHECK(keys_ini_path(ks) == keys_path);
    std::string first;
    {
        std::ifstream f(keys_path, std::ios::binary);
        first.assign(std::istreambuf_iterator<char>(f), std::istreambuf_iterator<char>());
    }
    CHECK(keys_ini_value(first, "cross") == "key 29");
    CHECK(apply_keys_file(ks, msg) && msg.find("ya tenia") != std::string::npos);
    ks.keys.clear();
    CHECK(apply_keys_file(ks, msg));  // sin cambios del launcher no toca nada
    ks.memcard.clear();
    ks.keys = {{"cross", "key 29"}};
    CHECK(!apply_keys_file(ks, msg));
    fs::remove_all(dir);

    if (failures) {
        std::fprintf(stderr, "%d fallas\n", failures);
        return 1;
    }
    std::puts("launcher core: todo OK");
    return 0;
}
