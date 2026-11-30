cmake_minimum_required(VERSION 3.20)
project(sbzr_japanese_native LANGUAGES C CXX)
set(CMAKE_POSITION_INDEPENDENT_CODE ON)
set(BUILD_SHARED_LIBS OFF CACHE BOOL "" FORCE)
set(LLAMA_BUILD_COMMON OFF CACHE BOOL "" FORCE)
set(LLAMA_BUILD_TESTS OFF CACHE BOOL "" FORCE)
set(LLAMA_BUILD_EXAMPLES OFF CACHE BOOL "" FORCE)
set(LLAMA_BUILD_TOOLS OFF CACHE BOOL "" FORCE)
set(LLAMA_CURL OFF CACHE BOOL "" FORCE)
add_subdirectory("${LLAMA_SOURCE}" llama)
add_library(sbzr_japanese_native MODULE japanese_rank.cc)
target_compile_features(sbzr_japanese_native PRIVATE cxx_std_17)
target_include_directories(sbzr_japanese_native PRIVATE "${LLAMA_SOURCE}/include" "${LUA_HEADERS}")
target_link_libraries(sbzr_japanese_native PRIVATE llama)
set_target_properties(sbzr_japanese_native PROPERTIES PREFIX "")
if(APPLE)
  target_link_options(sbzr_japanese_native PRIVATE "LINKER:-undefined,dynamic_lookup")
elseif(WIN32)
  target_compile_definitions(sbzr_japanese_native PRIVATE NOMINMAX)
  set(CMAKE_WINDOWS_EXPORT_ALL_SYMBOLS OFF)
  file(WRITE "${CMAKE_CURRENT_BINARY_DIR}/rime.def" [=[LIBRARY rime.dll
EXPORTS
  luaL_checklstring
  luaL_checkudata
  luaL_newmetatable
  luaL_optinteger
  lua_createtable
  lua_getfield
  lua_newuserdatauv
  lua_pushcclosure
  lua_pushnil
  lua_pushnumber
  lua_pushvalue
  lua_rawgeti
  lua_rawlen
  lua_rawseti
  lua_setfield
  lua_setmetatable
  lua_settop
  lua_tolstring
  lua_touserdata
  lua_type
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
  target_link_libraries(sbzr_japanese_native PRIVATE "${CMAKE_CURRENT_BINARY_DIR}/rime-lua.lib")
endif()
install(TARGETS sbzr_japanese_native LIBRARY DESTINATION lib RUNTIME DESTINATION lib)
