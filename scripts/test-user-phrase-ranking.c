#include <rime_api.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int find_candidate(RimeApi *api, RimeSessionId session,
                          const char *text, const char *comment) {
  RimeCandidateListIterator it;
  if (!api->candidate_list_begin(session, &it)) return -1;
  int found = -1;
  while (api->candidate_list_next(&it)) {
    if (strcmp(it.candidate.text, text) == 0 &&
        (comment ? (it.candidate.comment && strstr(it.candidate.comment, comment))
                 : (!it.candidate.comment || !strstr(it.candidate.comment, "自造词")))) {
      found = (int)it.index;
      break;
    }
  }
  api->candidate_list_end(&it);
  return found;
}

static void type(RimeApi *api, RimeSessionId session, const char *code) {
  for (const char *p = code; *p; ++p) api->process_key(session, *p, 0);
}

static int choose_and_commit(RimeApi *api, RimeSessionId session,
                             const char *code, const char *word) {
  type(api, session, code);
  int index = find_candidate(api, session, word, NULL);
  if (index < 0 || index >= 6) return 0;
  for (int i = 0; i < index; ++i)
    if (!api->process_key(session, 0xff09, 0)) return 0;  // Tab.
  if (!api->process_key(session, ' ', 0)) return 0;
  RIME_STRUCT(RimeCommit, commit);
  if (!api->get_commit(session, &commit)) return 0;
  int ok = strcmp(commit.text, word) == 0;
  api->free_commit(&commit);
  return ok;
}

static RimeApi *start(const char *dir, const char *schema, RimeSessionId *session) {
  RIME_STRUCT(RimeTraits, traits);
  static const char *modules[] = {"default", "plugins", "lua", NULL};
  traits.modules = modules;
  traits.user_data_dir = dir;
  traits.shared_data_dir = "/usr/share/rime-data";
  traits.app_name = "rime.test-user-phrase-ranking";
  RimeApi *api = rime_get_api();
  api->setup(&traits);
  api->initialize(&traits);
  *session = api->create_session();
  if (!*session || !api->select_schema(*session, schema)) return NULL;
  api->set_option(*session, "sbzr_nova_on", False);
  return api;
}

int main(int argc, char **argv) {
  if (argc < 4 || argc > 5) {
    fprintf(stderr, "usage: %s USER_DIR sbzr|sbzr_pinyin train COUNT|inspect|top\n", argv[0]);
    return 2;
  }
  const int full = strcmp(argv[2], "sbzr_pinyin") == 0;
  if (!full && strcmp(argv[2], "sbzr") != 0) return 2;
  if (!strcmp(argv[3], "train")) {
    if (argc != 5) return 2;
    const int count = atoi(argv[4]);
    for (int i = 0; i < count; ++i) {
      RimeSessionId session = 0;
      RimeApi *api = start(argv[1], argv[2], &session);
      if (!api) return 1;
      int ok;
      if (full) {
        ok = choose_and_commit(api, session, "fen", "分") &&
             choose_and_commit(api, session, "tong", "桶");
      } else {
        ok = choose_and_commit(api, session, "ffuo", "分") &&
             choose_and_commit(api, session, "ts", "桶");
      }
      api->destroy_session(session);
      api->finalize();
      if (!ok) return 1;
    }
    return 0;
  }
  if ((strcmp(argv[3], "inspect") && strcmp(argv[3], "top")) || argc != 4) return 2;
  RimeSessionId session = 0;
  RimeApi *api = start(argv[1], argv[2], &session);
  if (!api) return 1;
  type(api, session, full ? "fentong" : "ffuots");
  int custom = find_candidate(api, session, "分桶", "〔自造词〕");
  int native = find_candidate(api, session, "分桶", NULL);
  printf("schema=%s custom_rank=%d native_exact_rank=%d\n", argv[2], custom, native);
  api->destroy_session(session);
  api->finalize();
  // At one learning, native candidates may rank ahead; repeated selection raises it.
  return !strcmp(argv[3], "inspect") ? (custom > 0 ? 0 : 1)
                                      : (custom == 0 ? 0 : 1);
}
