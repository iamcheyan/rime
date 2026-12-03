#include <rime_api.h>
#include <stdio.h>
#include <string.h>

static int schema(RimeApi *api, RimeSessionId session, int keycode,
                  const char *expected) {
  if (!api->process_key(session, keycode, 4)) return 0;
  char current[128] = {0};
  api->get_current_schema(session, current, sizeof(current));
  printf("schema expected=%s actual=%s\n", expected, current);
  return strcmp(current, expected) == 0;
}

static int option(RimeApi *api, RimeSessionId session, const char *name,
                  Bool expected) {
  const Bool actual = api->get_option(session, name);
  printf("option %s expected=%d actual=%d\n", name, expected, actual);
  return actual == expected;
}

static RimeApi *start(const char *directory) {
  RIME_STRUCT(RimeTraits, traits);
  static const char *modules[] = {"default", "plugins", "lua", NULL};
  traits.modules = modules;
  traits.user_data_dir = directory;
  traits.shared_data_dir = "/usr/share/rime-data";
  traits.app_name = "rime.test-option-persistence";
  RimeApi *api = rime_get_api();
  api->setup(&traits);
  api->initialize(&traits);
  return api;
}

int main(int argc, char **argv) {
  if (argc != 3 || (strcmp(argv[2], "fresh") && strcmp(argv[2], "write") && strcmp(argv[2], "verify"))) {
    fprintf(stderr, "usage: %s DISPOSABLE_USER_DIR fresh|write|verify\n", argv[0]);
    return 2;
  }
  RimeApi *api = start(argv[1]);
  RimeSessionId session = api->create_session();
  int ok = session && api->select_schema(session, "sbzr");
  if (!ok) return 1;

  if (!strcmp(argv[2], "fresh")) {
    ok &= option(api, session, "sbzr_nova_on", True);
    ok &= option(api, session, "enable_en", True);
    ok &= schema(api, session, '.', "jaroomaji");
    ok &= option(api, session, "jp_gpt2_on", True);
    ok &= option(api, session, "enable_en", True);
    ok &= api->select_schema(session, "sbzr_mix");
    ok &= option(api, session, "enable_en", True);
    ok &= api->select_schema(session, "easy_en");
    ok &= option(api, session, "ascii_mode", False);
  } else if (!strcmp(argv[2], "write")) {
    ok &= api->process_key(session, 0xffc5, 5) != 0; // Ctrl+Shift+F8: Nova off.
    ok &= option(api, session, "sbzr_nova_on", False);
    api->set_option(session, "ascii_punct", True);
    api->set_option(session, "zh_trad", True);
    api->set_option(session, "enable_en", False);
    ok &= schema(api, session, '.', "jaroomaji");
    ok &= api->process_key(session, 'j', 5) != 0; // Ctrl+Shift+J: Zenz off.
    ok &= option(api, session, "jp_gpt2_on", False);
    api->set_option(session, "full_shape", True);
    api->set_option(session, "enable_en", False);
    ok &= api->select_schema(session, "sbzr_pinyin");
    api->set_option(session, "ascii_punct", True);
    api->set_option(session, "zh_trad", True);
    api->set_option(session, "enable_en", False);
    ok &= option(api, session, "sbzr_nova_on", False);
    ok &= schema(api, session, '.', "jaroomaji");
    ok &= schema(api, session, ',', "sbzr");
    ok &= option(api, session, "sbzr_nova_on", False);
    ok &= option(api, session, "ascii_punct", True);
    ok &= option(api, session, "zh_trad", True);
    ok &= option(api, session, "enable_en", False);
    ok &= schema(api, session, '.', "jaroomaji");
    ok &= option(api, session, "jp_gpt2_on", False);
    ok &= option(api, session, "full_shape", True);
    ok &= option(api, session, "enable_en", False);
    ok &= api->select_schema(session, "sbzr_mix");
    api->set_option(session, "enable_en", False);
    api->set_option(session, "ascii_punct", True);
    api->set_option(session, "zh_trad", True);
    ok &= api->select_schema(session, "easy_en");
    api->set_option(session, "ascii_mode", True);
  } else {
    ok &= option(api, session, "sbzr_nova_on", False);
    ok &= option(api, session, "ascii_punct", True);
    ok &= option(api, session, "zh_trad", True);
    ok &= option(api, session, "enable_en", False);
    ok &= schema(api, session, '.', "jaroomaji");
    ok &= option(api, session, "jp_gpt2_on", False);
    ok &= option(api, session, "full_shape", True);
    ok &= option(api, session, "enable_en", False);
    ok &= schema(api, session, ',', "sbzr");
    ok &= option(api, session, "sbzr_nova_on", False);
    ok &= api->select_schema(session, "sbzr_pinyin");
    ok &= option(api, session, "sbzr_nova_on", False);
    ok &= option(api, session, "ascii_punct", True);
    ok &= option(api, session, "zh_trad", True);
    ok &= option(api, session, "enable_en", False);
    ok &= api->select_schema(session, "sbzr_mix");
    ok &= option(api, session, "enable_en", False);
    ok &= option(api, session, "ascii_punct", True);
    ok &= option(api, session, "zh_trad", True);
    ok &= api->select_schema(session, "easy_en");
    ok &= option(api, session, "ascii_mode", True);
  }

  api->destroy_session(session);
  api->finalize();
  return ok ? 0 : 1;
}
