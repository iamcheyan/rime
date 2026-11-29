#include <lua.h>
#include <lauxlib.h>
#include <stddef.h>

extern void *jp_decoder_open(const char *path);
extern void jp_decoder_close(void *session);
extern int jp_decoder_convert_with_context(void *session, const char *reading,
                                           const char *context,
                                           void (*emit)(const char *, void *), void *data);
extern int jp_decoder_poll(void *session, const char *reading, const char *context,
                           void (*emit)(const char *, void *), void *data);
static const char *type = "jaroomaji.setsuna";

static int close_session(lua_State *L) {
    void **s = luaL_checkudata(L, 1, type);
    jp_decoder_close(*s);
    *s = NULL;
    return 0;
}

static int open_session(lua_State *L) {
    const char *path = luaL_checkstring(L, 1);
    void **s = lua_newuserdata(L, sizeof(*s));
    *s = jp_decoder_open(path);
    luaL_setmetatable(L, type);
    return *s ? 1 : 0;
}

struct batch { char text[6][1024]; int count; };
static void copy_candidate(const char *text, void *data) {
    struct batch *b = data;
    size_t n = 0;
    while (n < sizeof(b->text[0]) && text[n]) ++n;
    if (b->count >= 6 || n == sizeof(b->text[0])) return;
    for (size_t i = 0; i <= n; ++i) b->text[b->count][i] = text[i];
    ++b->count;
}

static int convert_impl(lua_State *L, int poll_only) {
    void **s = luaL_checkudata(L, 1, type);
    const char *reading = luaL_checkstring(L, 2);
    const char *context = luaL_optstring(L, 3, "");
    struct batch b = {0};
    if (!*s) return 0;
    int ok = poll_only ? jp_decoder_poll(*s, reading, context, copy_candidate, &b)
                       : jp_decoder_convert_with_context(*s, reading, context, copy_candidate, &b);
    if (!ok) return 0;
    lua_createtable(L, b.count, 0);
    for (int i = 0; i < b.count; ++i) {
        lua_pushstring(L, b.text[i]);
        lua_rawseti(L, -2, i + 1);
    }
    return 1;
}

static int convert(lua_State *L) { return convert_impl(L, 0); }
static int poll(lua_State *L) { return convert_impl(L, 1); }

#ifdef _WIN32
__declspec(dllexport)
#endif
int luaopen_jaroomaji_setsuna(lua_State *L) {
    luaL_newmetatable(L, type);
    lua_pushcfunction(L, close_session);
    lua_setfield(L, -2, "__gc");
    lua_pushvalue(L, -1);
    lua_setfield(L, -2, "__index");
    lua_pushcfunction(L, convert);
    lua_setfield(L, -2, "convert");
    lua_pushcfunction(L, poll);
    lua_setfield(L, -2, "poll");
    lua_pop(L, 1);
    lua_newtable(L);
    lua_pushcfunction(L, open_session);
    lua_setfield(L, -2, "open");
    return 1;
}
