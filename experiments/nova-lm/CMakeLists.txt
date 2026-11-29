cmake_minimum_required(VERSION 3.20)
project(sbzr_nova_native LANGUAGES C CXX)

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
# With tied weights, the embedding tensor can also serve as the output
# projection unless the latter needs a different (repacked) CPU layout.
set(tied_copy [=[if (!strcmp(gguf_get_tensor_name(g, i), "token_embd.weight")) {  // tied output head]=])
set(tied_repack [=[if (repack && ggml_is_quantized(dst[i].first->type) && !strcmp(gguf_get_tensor_name(g, i), "token_embd.weight")) {  // tied output head]=])
set(output_lookup [=[out_ = W("output.weight");]=])
string(FIND "${tree_lm}" "${tied_copy}" copy_at)
string(FIND "${tree_lm}" "${output_lookup}" lookup_at)
if(copy_at LESS 0 OR lookup_at LESS 0)
  message(FATAL_ERROR "Nova tied-weight layout changed; review the pinned TreeLM header")
endif()
string(REPLACE "${tied_copy}" "${tied_repack}" tree_lm "${tree_lm}")
string(REPLACE "${output_lookup}" "${output_lookup}\n    if (!out_ && !has_out) out_ = wte_;" tree_lm "${tree_lm}")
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
  set(CMAKE_WINDOWS_EXPORT_ALL_SYMBOLS OFF)
  if(NOT MSVC)
    message(FATAL_ERROR "Build with Visual Studio C++ Build Tools")
  endif()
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
  execute_process(COMMAND "${CMAKE_AR}" /NOLOGO "/DEF:${CMAKE_CURRENT_BINARY_DIR}/rime.def"
    "/OUT:${CMAKE_CURRENT_BINARY_DIR}/rime-lua.lib" "/MACHINE:${NOVA_WINDOWS_MACHINE}"
    COMMAND_ERROR_IS_FATAL ANY)
  target_link_libraries(sbzr_nova_native PRIVATE "${CMAKE_CURRENT_BINARY_DIR}/rime-lua.lib")
endif()
install(TARGETS sbzr_nova_native LIBRARY DESTINATION lib RUNTIME DESTINATION lib)
