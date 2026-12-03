#include <rime_api.h>
#include <stdio.h>
#include <string.h>

static void type(RimeApi *api, RimeSessionId session, const char *input) {
  for (; *input; ++input) api->process_key(session, *input, 0);
}

static int candidate_index(RimeApi *api, RimeSessionId session,
                           const char *text) {
  RimeCandidateListIterator iterator;
  if (!api->candidate_list_begin(session, &iterator)) return -1;
  int index = -1;
  while (api->candidate_list_next(&iterator)) {
    if (strcmp(iterator.candidate.text, text) == 0) {
      index = (int)iterator.index;
      break;
    }
  }
  api->candidate_list_end(&iterator);
  return index;
}

static int candidate_index_comment(RimeApi *api, RimeSessionId session,
                                   const char *text, const char *comment) {
  RimeCandidateListIterator iterator;
  if (!api->candidate_list_begin(session, &iterator)) return -1;
  int index = -1;
  while (api->candidate_list_next(&iterator)) {
    if (strcmp(iterator.candidate.text, text) == 0 && iterator.candidate.comment &&
        strstr(iterator.candidate.comment, comment)) {
      index = (int)iterator.index;
      break;
    }
  }
  api->candidate_list_end(&iterator);
  return index;
}

static int commit_equals(RimeApi *api, RimeSessionId session,
                         const char *expected);

static int commit_at_index(RimeApi *api, RimeSessionId session, int index,
                           const char *expected) {
  if (index < 0 || index >= 6) return 0;
  for (int i = 0; i < index; ++i)
    if (!api->process_key(session, 0xff09, 0)) return 0;
  return commit_equals(api, session, expected);
}

static int commit_equals(RimeApi *api, RimeSessionId session,
                        const char *expected) {
  api->process_key(session, ' ', 0);
  RIME_STRUCT(RimeCommit, commit);
  if (!api->get_commit(session, &commit)) return 0;
  printf("commit=%s\n", commit.text);
  const int matches = strcmp(commit.text, expected) == 0;
  api->free_commit(&commit);
  return matches;
}

int main(int argc, char **argv) {
  if (argc != 4) {
    fprintf(stderr, "usage: %s USER_DIR SCHEMA train|recall\n", argv[0]);
    return 2;
  }

  RIME_STRUCT(RimeTraits, traits);
  const char *modules[] = {"default", "plugins", "lua", NULL};
  traits.modules = modules;
  traits.user_data_dir = argv[1];
  traits.shared_data_dir = "/usr/share/rime-data";
  traits.app_name = "rime.test-user-phrase";

  RimeApi *api = rime_get_api();
  api->setup(&traits);
  api->initialize(&traits);
  const RimeSessionId session = api->create_session();
  int ok = api->select_schema(session, argv[2]);
  api->set_option(session, "sbzr_nova_on", False);

  const int full_pinyin = strcmp(argv[2], "sbzr_pinyin") == 0;
  const int train = strcmp(argv[3], "train") == 0;
  const char *code = full_pinyin ? "fentong" : "ffuots";

  if (train) {
    type(api, session, full_pinyin ? "fen" : "ffuo");
    int index = candidate_index(api, session, "分");
    printf("分 index=%d\n", index);
    ok &= index >= 0 && api->select_candidate(session, (size_t)index);
    ok &= commit_equals(api, session, "分");

    type(api, session, full_pinyin ? "tong" : "ts");
    index = candidate_index(api, session, "桶");
    printf("桶 index=%d\n", index);
    ok &= index >= 0 && api->select_candidate(session, (size_t)index);
    ok &= commit_equals(api, session, "桶");
  } else {
    type(api, session, code);
    const int index = candidate_index_comment(api, session, "分桶", "自造词");
    printf("recall schema=%s code=%s learned_分桶_index=%d\n", argv[2], code, index);
    ok &= commit_at_index(api, session, index, "分桶");
  }

  api->destroy_session(session);
  api->finalize();
  return ok ? 0 : 1;
}
