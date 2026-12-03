cmake_minimum_required(VERSION 3.20)
project(ss_launcher CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

# El nucleo (sin SDL ni ImGui) y su prueba: se compilan siempre.
add_library(launcher_core STATIC src/core.cpp)
target_include_directories(launcher_core PUBLIC src)

enable_testing()
add_executable(launcher_core_test tests/core_test.cpp)
target_link_libraries(launcher_core_test PRIVATE launcher_core)
add_test(NAME launcher_core COMMAND launcher_core_test)

# Prueba del lanzador de procesos: usa Python (-DLAUNCHER_PYTHON=<ruta> si no esta como "python" en el PATH).
set(LAUNCHER_PYTHON "python" CACHE STRING "Python para launcher_process_test")
add_executable(launcher_process_test tests/process_test.cpp src/process.cpp)
target_link_libraries(launcher_process_test PRIVATE launcher_core)
add_test(NAME launcher_process COMMAND launcher_process_test ${LAUNCHER_PYTHON})

# La ventana: necesita SDL2 (find_package, p. ej. -DCMAKE_PREFIX_PATH=<carpeta de SDL2>) y Dear ImGui
# (python tools/launcher/fetch_imgui.py baja una version fija a build/deps/imgui, o -DIMGUI_DIR=<carpeta>).
set(IMGUI_DIR "${CMAKE_SOURCE_DIR}/../build/deps/imgui" CACHE PATH "Dear ImGui (carpeta con imgui.h y backends/)")
option(LAUNCHER_REQUIRE_SDL "Fallar si falta SDL2 o ImGui (para CI)" OFF)
find_package(SDL2 QUIET)
if(SDL2_FOUND AND EXISTS "${IMGUI_DIR}/imgui.h")
    # Que SDL acepte de verdad los mapeos de mando que arma el launcher (mando virtual, sin hardware)
    add_executable(launcher_sdl_test tests/sdl_mapping_test.cpp src/controls.cpp)
    target_link_libraries(launcher_sdl_test PRIVATE launcher_core SDL2::SDL2)
    add_test(NAME launcher_sdl_mapping COMMAND launcher_sdl_test)
    if(WIN32)
        add_custom_command(TARGET launcher_sdl_test POST_BUILD COMMAND ${CMAKE_COMMAND} -E copy_if_different $<TARGET_FILE:SDL2::SDL2> $<TARGET_FILE_DIR:launcher_sdl_test>)
    endif()
    add_executable(ss-launcher
        src/main.cpp src/process.cpp src/controls.cpp
        ${IMGUI_DIR}/imgui.cpp ${IMGUI_DIR}/imgui_draw.cpp ${IMGUI_DIR}/imgui_tables.cpp ${IMGUI_DIR}/imgui_widgets.cpp
        ${IMGUI_DIR}/backends/imgui_impl_sdl2.cpp ${IMGUI_DIR}/backends/imgui_impl_sdlrenderer2.cpp)
    target_include_directories(ss-launcher PRIVATE ${IMGUI_DIR} ${IMGUI_DIR}/backends)
    # SDL2main va ANTES que SDL2: usa funciones de SDL2 y el enlazador de GNU resuelve de izquierda a derecha
    if(WIN32)
        target_link_libraries(ss-launcher PRIVATE launcher_core SDL2::SDL2main SDL2::SDL2)
    else()
        target_link_libraries(ss-launcher PRIVATE launcher_core SDL2::SDL2)
    endif()
    if(WIN32)
        add_custom_command(TARGET ss-launcher POST_BUILD COMMAND ${CMAKE_COMMAND} -E copy_if_different $<TARGET_FILE:SDL2::SDL2> $<TARGET_FILE_DIR:ss-launcher>)
    endif()
elseif(LAUNCHER_REQUIRE_SDL)
    message(FATAL_ERROR "LAUNCHER_REQUIRE_SDL: falta SDL2 o ImGui (${IMGUI_DIR}); sin ellos se saltarian la ventana y launcher_sdl_mapping")
else()
    message(STATUS "ss-launcher (ventana) NO se compila: falta SDL2 o ImGui (${IMGUI_DIR}). El nucleo y su prueba si.")
endif()
