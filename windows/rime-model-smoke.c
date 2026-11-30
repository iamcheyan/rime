#include <windows.h>
#include <rime_api.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static char *utf8_from_wide(const wchar_t *value) {
  int size = WideCharToMultiByte(CP_UTF8, 0, value, -1, NULL, 0, NULL, NULL);
  if (size <= 0) return NULL;
  char *result = (char *)calloc((size_t)size, 1);
  if (!result) return NULL;
  if (!WideCharToMultiByte(CP_UTF8, 0, value, -1, result, size, NULL, NULL)) {
    free(result);
    return NULL;
  }
  return result;
}

static void print_candidates(RimeApi *api, RimeSessionId session) {
  RimeCandidateListIterator iterator;
  if (!api->candidate_list_begin(session, &iterator)) {
    printf("CANDIDATES\t<unavailable>\n");
    return;
  }
  for (int i = 0; i < 20 && api->candidate_list_next(&iterator); ++i) {
    printf("CANDIDATE\t%d\t%s\t%s\n", i + 1,
           iterator.candidate.text ? iterator.candidate.text : "",
           iterator.candidate.comment ? iterator.candidate.comment : "");
  }
  api->candidate_list_end(&iterator);
}

int wmain(int argc, wchar_t **wargv) {
  if (argc != 8) {
    fprintf(stderr, "usage: rime-model-smoke.exe RIME_DLL USER_DIR SHARED_DIR SCHEMA INPUT OPTION ENABLED\n");
    return 2;
  }
  char *args[8] = {0};
  for (int i = 1; i < argc; ++i) {
    args[i] = utf8_from_wide(wargv[i]);
    if (!args[i]) {
      fprintf(stderr, "ERROR\targument UTF-8 conversion failed at %d\n", i);
      return 3;
    }
  }
  HMODULE library = LoadLibraryW(wargv[1]);
  if (!library) {
    fprintf(stderr, "ERROR\tLoadLibrary(rime.dll) failed\twin32=%lu\n", (unsigned long)GetLastError());
    return 10;
  }
  RimeApi *(*get_api)(void) = (RimeApi *(*)(void))GetProcAddress(library, "rime_get_api");
  if (!get_api) {
    fprintf(stderr, "ERROR\trime_get_api export not found\n");
    FreeLibrary(library);
    return 11;
  }
  RimeApi *api = get_api();
  if (!api) {
    fprintf(stderr, "ERROR\trime_get_api returned null\n");
    FreeLibrary(library);
    return 12;
  }
  const char *modules[] = {"default", "lua", NULL};
  RIME_STRUCT(RimeTraits, traits);
  traits.shared_data_dir = args[3];
  traits.user_data_dir = args[2];
  traits.app_name = "rime.windows.model.smoke";
  traits.modules = modules;
  traits.min_log_level = 2;
  api->setup(&traits);
  api->initialize(&traits);
  RimeSessionId session = api->create_session();
  if (!session) {
    fprintf(stderr, "ERROR\tcreate_session failed\n");
    api->finalize();
    FreeLibrary(library);
    return 13;
  }
  if (!api->select_schema(session, args[4])) {
    fprintf(stderr, "ERROR\tselect_schema failed\t%s\n", args[4]);
    api->destroy_session(session);
    api->finalize();
    FreeLibrary(library);
    return 14;
  }
  int enabled = atoi(args[7]) != 0;
  api->set_option(session, args[6], enabled);
  printf("HOST_LOADED\trime.dll\nSCHEMA_SELECTED\t%s\nOPTION\t%s\t%d\nINPUT\t%s\n",
         args[4], args[6], enabled, args[5]);
  for (const unsigned char *p = (const unsigned char *)args[5]; *p; ++p) {
    if (!api->process_key(session, *p, 0)) {
      fprintf(stderr, "ERROR\tprocess_key failed\tbyte=%u\n", (unsigned)*p);
      api->destroy_session(session);
      api->finalize();
      FreeLibrary(library);
      return 15;
    }
  }
  print_candidates(api, session);
  RIME_STRUCT(RimeCommit, commit);
  api->process_key(session, ' ', 0);
  if (api->get_commit(session, &commit)) {
    printf("SPACE_COMMIT\t%s\n", commit.text ? commit.text : "");
    api->free_commit(&commit);
  } else {
    printf("SPACE_COMMIT\t<none>\n");
  }
  api->destroy_session(session);
  api->finalize();
  FreeLibrary(library);
  for (int i = 1; i < argc; ++i) free(args[i]);
  return 0;
}
