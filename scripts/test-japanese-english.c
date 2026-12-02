/* Compile with: cc -Wall -Wextra scripts/test-japanese-english.c -o test $(pkg-config --libs rime)
 * Run against a freshly deployed, disposable all-schemas installation. */
#include <rime_api.h>
#include <stdio.h>
#include <string.h>

static int check(RimeApi *api, RimeSessionId session, const char *input,
                 const char *expected, int should_find, int first) {
  api->clear_composition(session);
  for (const char *key = input; *key; ++key) api->process_key(session, *key, 0);
  RimeCandidateListIterator iterator;
  int index = -1;
  if (api->candidate_list_begin(session, &iterator)) {
    while (api->candidate_list_next(&iterator)) {
      if (strcmp(iterator.candidate.text, expected) == 0) {
        index = iterator.index;
        break;
      }
      if (first || iterator.index >= 49) break;
    }
    api->candidate_list_end(&iterator);
  }
  printf("%s -> %s (candidate %d, expected %s)\n", input, expected, index,
         should_find ? "present" : "absent");
  if (index < 0 || !should_find) return (index >= 0) == should_find;
  if (index > 0 && !api->highlight_candidate(session, (size_t)index)) return 0;
  if (!api->process_key(session, ' ', 0)) return 0;
  RIME_STRUCT(RimeCommit, commit);
  if (!api->get_commit(session, &commit)) return 0;
  int ok = strcmp(commit.text, expected) == 0;
  printf("committed: %s\n", commit.text);
  api->free_commit(&commit);
  return ok;
}

int main(int argc, char **argv) {
  if (argc != 2) {
    fprintf(stderr, "usage: %s DISPOSABLE_USER_DIR\n", argv[0]);
    return 2;
  }
  RIME_STRUCT(RimeTraits, traits);
  const char *modules[] = {"default", "plugins", "lua", NULL};
  traits.modules = modules;
  traits.user_data_dir = argv[1];
  traits.shared_data_dir = "/usr/share/rime-data";
  traits.app_name = "rime.test-japanese-english";
  RimeApi *api = rime_get_api();
  if (!RIME_API_AVAILABLE(api, highlight_candidate)) {
    fprintf(stderr, "This test requires librime with highlight_candidate.\n");
    return 2;
  }
  api->setup(&traits);
  api->initialize(&traits);
  RimeSessionId session = api->create_session();
  int ok = session && api->select_schema(session, "jaroomaji");
  if (ok) {
    api->set_option(session, "ascii_mode", False);
    api->set_option(session, "jp_gpt2_on", False);
    api->set_option(session, "enable_en", True);
    ok &= check(api, session, "nihon", "日本", 1, 1);
    ok &= check(api, session, "cherrypic", "cherry-pick", 1, 0);
    ok &= check(api, session, "keyboar", "keyboard", 1, 0);
    api->set_option(session, "enable_en", False);
    ok &= check(api, session, "cherrypic", "cherry-pick", 0, 0);
    ok &= check(api, session, "nihon", "日本", 1, 1);
    api->set_option(session, "enable_en", True);
    ok &= check(api, session, "cherrypic", "cherry-pick", 1, 0);
    api->clear_composition(session);
    ok &= api->select_schema(session, "sbzr");
    api->set_option(session, "sbzr_nova_on", False);
    api->set_option(session, "enable_en", True);
    ok &= check(api, session, "cherrypic", "cherry-pick", 1, 0);
  }
  if (session) api->destroy_session(session);
  api->finalize();
  return ok ? 0 : 1;
}
