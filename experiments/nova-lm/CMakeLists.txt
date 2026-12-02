cmake_minimum_required(VERSION 3.20)
if(POLICY CMP0091)
  cmake_policy(SET CMP0091 NEW)
endif()
project(sbzr_nova_native LANGUAGES C CXX)
if(MSVC)
  # Statically link the MSVC C/C++ runtime (/MT) just like official Weasel rime.dll
  # so sbzr_nova_native.dll is a self-contained single DLL with zero external CRT/C++ DLL dependencies.
  set(CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreaded")
endif()

set(BUILD_SHARED_LIBS OFF)
set(CMAKE_POSITION_INDEPENDENT_CODE ON)
set(GGML_BUILD_TESTS OFF CACHE BOOL "" FORCE)
set(GGML_BUILD_EXAMPLES OFF CACHE BOOL "" FORCE)
set(GGML_OPENMP OFF CACHE BOOL "" FORCE)
set(GGML_METAL OFF CACHE BOOL "" FORCE)
set(GGML_BLAS OFF CACHE BOOL "" FORCE)
add_subdirectory("${GGML_SOURCE}" ggml EXCLUDE_FROM_ALL)
find_package(Threads REQUIRED)

# Upstream's secondary tensor-data read needs ggml's UTF-8 path handling on Windows.
file(READ "${NOVA_SOURCE}/nova-lm/tree_lm.h" tree_lm)
string(REPLACE "fopen(path.c_str(), \"rb\")" "ggml_fopen(path.c_str(), \"rb\")" tree_lm "${tree_lm}")
file(WRITE "${CMAKE_CURRENT_BINARY_DIR}/tree_lm.h" "${tree_lm}")

add_library(sbzr_nova_native MODULE lua_bridge.cc)
target_compile_features(sbzr_nova_native PRIVATE cxx_std_17)
target_include_directories(sbzr_nova_native PRIVATE "${CMAKE_CURRENT_BINARY_DIR}" "${LUA_HEADERS}")
target_link_libraries(sbzr_nova_native PRIVATE ggml Threads::Threads)
set_target_properties(sbzr_nova_native PROPERTIES PREFIX "")
if(APPLE)
  target_link_options(sbzr_nova_native PRIVATE "LINKER:-undefined,dynamic_lookup")
  target_link_libraries(sbzr_nova_native PRIVATE "-framework Accelerate")
elseif(WIN32)
  target_compile_definitions(sbzr_nova_native PRIVATE NOMINMAX)
  if(MSVC)
    target_compile_options(sbzr_nova_native PRIVATE /utf-8)
  endif()
  set(CMAKE_WINDOWS_EXPORT_ALL_SYMBOLS OFF)
  file(WRITE "${CMAKE_CURRENT_BINARY_DIR}/rime.def" [=[LIBRARY rime.dll
EXPORTS
  luaL_checkinteger
  luaL_checklstring
  luaL_checktype
  luaL_checkudata
  luaL_newmetatable
  luaL_optinteger
  lua_createtable
  lua_getfield
  lua_newuserdatauv
  lua_pushboolean
  lua_pushcclosure
  lua_pushinteger
  lua_pushnil
  lua_pushnumber
  lua_pushvalue
  lua_rawgeti
  lua_rawlen
  lua_rawseti
  lua_setfield
  lua_setmetatable
  lua_settop
  lua_toboolean
  lua_tolstring
  lua_touserdata
]=])
  if(MSVC)
    execute_process(COMMAND "${CMAKE_AR}" /NOLOGO "/DEF:${CMAKE_CURRENT_BINARY_DIR}/rime.def"
      "/OUT:${CMAKE_CURRENT_BINARY_DIR}/rime-lua.lib" "/MACHINE:${NOVA_WINDOWS_MACHINE}"
      COMMAND_ERROR_IS_FATAL ANY)
  else()
    if(CMAKE_DLLTOOL)
      set(NOVA_DLLTOOL "${CMAKE_DLLTOOL}")
    else()
      find_program(NOVA_DLLTOOL NAMES "${CMAKE_C_COMPILER_TARGET}-dlltool" dlltool REQUIRED)
    endif()
    if(NOVA_WINDOWS_MACHINE STREQUAL "X64")
      set(NOVA_DLLTOOL_MACHINE i386:x86-64)
    elseif(NOVA_WINDOWS_MACHINE STREQUAL "X86")
      set(NOVA_DLLTOOL_MACHINE i386)
    else()
      set(NOVA_DLLTOOL_MACHINE arm64)
    endif()
    execute_process(COMMAND "${NOVA_DLLTOOL}" --input-def "${CMAKE_CURRENT_BINARY_DIR}/rime.def"
      --output-lib "${CMAKE_CURRENT_BINARY_DIR}/rime-lua.lib" --dllname rime.dll
      --machine "${NOVA_DLLTOOL_MACHINE}" COMMAND_ERROR_IS_FATAL ANY)
  endif()
  target_link_libraries(sbzr_nova_native PRIVATE "${CMAKE_CURRENT_BINARY_DIR}/rime-lua.lib")
endif()
add_executable(nova_context_probe context_probe.cc)
target_compile_features(nova_context_probe PRIVATE cxx_std_17)
target_include_directories(nova_context_probe PRIVATE "${CMAKE_CURRENT_BINARY_DIR}" "${GGML_SOURCE}/include")
target_link_libraries(nova_context_probe PRIVATE ggml Threads::Threads)

install(TARGETS sbzr_nova_native LIBRARY DESTINATION lib RUNTIME DESTINATION lib)
