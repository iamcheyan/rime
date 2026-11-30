#include <windows.h>
#include <rime_api.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static long long log_offset = 0;
static int model_loaded = 0;
static int model_scored = 0;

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

static void print_log_delta(void) {
  const char *path = getenv("RIME_MODEL_DIAGNOSTIC_LOG");
  if (!path || !*path) return;
  FILE *file = fopen(path, "rb");
  if (!file) return;
  if (_fseeki64(file, log_offset, SEEK_SET) != 0) {
    fclose(file);
    return;
  }
  char line[4096];
  while (fgets(line, sizeof(line), file)) {
    fputs("MODEL_LOG\t", stdout);
    fputs(line, stdout);
    if (strstr(line, "model_load_ok") || strstr(line, "scorer_ready")) {
      model_loaded = 1;
      puts("MODEL_STATUS\tLOADED");
    }
    if (strstr(line, "score_ok")) {
      model_scored = 1;
      puts("MODEL_STATUS\tSCORE_CONFIRMED");
    }
    if (strstr(line, "_failed") || strstr(line, "score_failed") || strstr(line, "scorer_unavailable")) {
      puts("MODEL_STATUS\tERROR_SEE_MODEL_LOG");
    }
  }
  log_offset = _ftelli64(file);
  fclose(file);
  fflush(stdout);
}

static void print_candidates(RimeApi *api, RimeSessionId session) {
  RimeCandidateListIterator iterator;
  if (!api->candidate_list_begin(session, &iterator)) {
    printf("CANDIDATES\t<unavailable>\n");
    return;
  }
  int count = 0;
  while (count < 20 && api->candidate_list_next(&iterator)) {
    printf("CANDIDATE\t%d\t%s\t%s\n", ++count,
           iterator.candidate.text ? iterator.candidate.text : "",
           iterator.candidate.comment ? iterator.candidate.comment : "");
  }
  api->candidate_list_end(&iterator);
  if (count == 0) puts("CANDIDATES\t<empty>");
}

static int select_schema(RimeApi *api, RimeSessionId session, const char *schema) {
  const char *option = !strcmp(schema, "jaroomaji") ? "jp_gpt2_on" : "sbzr_nova_on";
  if (!api->select_schema(session, schema)) {
    fprintf(stderr, "ERROR\tselect_schema failed\t%s\n", schema);
    return 0;
  }
  printf("SCHEMA_SELECTED\t%s\n", schema);
  printf("OPTION\t%s\t%d\n", option, api->get_option(session, option));
  return 1;
}

static int set_model_option(RimeApi *api, RimeSessionId session, const char *schema, int enabled) {
  const char *option = !strcmp(schema, "jaroomaji") ? "jp_gpt2_on" : "sbzr_nova_on";
  api->set_option(session, option, enabled);
  printf("OPTION\t%s\t%d\n", option, enabled);
  return 1;
}

static int process_input(RimeApi *api, RimeSessionId session, const char *input) {
  api->clear_composition(session);
  printf("INPUT\t%s\n", input);
  for (const unsigned char *p = (const unsigned char *)input; *p; ++p) {
    if (!api->process_key(session, *p, 0)) {
      fprintf(stderr, "ERROR\tprocess_key failed\tbyte=%u\n", (unsigned)*p);
      return 0;
    }
  }
  print_candidates(api, session);
  print_log_delta();
  return 1;
}

static void commit_space(RimeApi *api, RimeSessionId session) {
  RIME_STRUCT(RimeCommit, commit);
  api->process_key(session, ' ', 0);
  if (api->get_commit(session, &commit)) {
    printf("SPACE_COMMIT\t%s\n", commit.text ? commit.text : "");
    api->free_commit(&commit);
  } else {
    printf("SPACE_COMMIT\t<none>\n");
  }
  print_log_delta();
}

static void help(void) {
  puts("COMMANDS");
  puts("  :help                 show this help");
  puts("  :schema zh|ja        select sbzr or jaroomaji");
  puts("  :on / :off            enable or disable the current model");
  puts("  :toggle               toggle the current model");
  puts("  :space                commit the current candidates with Space");
  puts("  :clear                clear the current composition");
  puts("  :log                  print new model log lines");
  puts("  :status               print model load/score status");
  puts("  :demo zh              try several known long Chinese inputs");
  puts("  :demo ja              commit Japanese context, then try hashi");
  puts("  :quit                 exit");
  puts("  any other line        type it in the current schema");
  puts("");
  puts("Japanese recipe: :schema ja, :on, type kawanikakaru, :space, then type hashi.");
  puts("Chinese recipe: :schema zh, :on, then try a long code such as rgnsdycivjzdkeyicjkksomy.");
}

static void demo(RimeApi *api, RimeSessionId session, const char *schema) {
  if (!strcmp(schema, "jaroomaji")) {
    puts("DEMO\tJapanese context: kawanikakaru -> Space -> hashi");
    process_input(api, session, "kawanikakaru");
    commit_space(api, session);
    process_input(api, session, "hashi");
    return;
  }
  const char *cases[] = {
      "wozlxbls", "wozlxblswdhfni", "rgnsdycivjzdkeyicjkksomy",
      "jntmxwbjzihbwomfyiqiqucifj", NULL};
  for (int i = 0; cases[i]; ++i) {
    printf("DEMO\tChinese case %d/%d\n", i + 1, 4);
    process_input(api, session, cases[i]);
    if (model_scored) break;
  }
}

static int interactive(RimeApi *api, RimeSessionId session) {
  char line[4096];
  char schema[32] = "sbzr";
  select_schema(api, session, schema);
  puts("Rime model interactive smoke test started.");
  puts("This uses the real rime.dll, user directory, schema, Lua filters, native DLL and GGUF.");
  help();
  printf("rime-test> ");
  fflush(stdout);
  while (fgets(line, sizeof(line), stdin)) {
    line[strcspn(line, "\r\n")] = 0;
    if (!line[0]) { printf("rime-test> "); fflush(stdout); continue; }
    if (!strcmp(line, ":quit") || !strcmp(line, ":q")) break;
    if (!strcmp(line, ":help")) help();
    else if (!strcmp(line, ":space")) commit_space(api, session);
    else if (!strcmp(line, ":clear")) { api->clear_composition(session); puts("CLEARED"); }
    else if (!strcmp(line, ":log")) print_log_delta();
    else if (!strcmp(line, ":status")) printf("MODEL_STATUS\tloaded=%d\tscored=%d\n", model_loaded, model_scored);
    else if (!strcmp(line, ":on") || !strcmp(line, ":off") || !strcmp(line, ":toggle")) {
      const char *option = !strcmp(schema, "jaroomaji") ? "jp_gpt2_on" : "sbzr_nova_on";
      int current = api->get_option(session, option);
      int next = !strcmp(line, ":on") ? 1 : !strcmp(line, ":off") ? 0 : !current;
      set_model_option(api, session, schema, next);
    } else if (!strncmp(line, ":schema ", 8)) {
      const char *requested = line + 8;
      if (!strcmp(requested, "zh") || !strcmp(requested, "sbzr")) strcpy(schema, "sbzr");
      else if (!strcmp(requested, "ja") || !strcmp(requested, "jaroomaji")) strcpy(schema, "jaroomaji");
      else fprintf(stderr, "ERROR\tunknown schema; use zh or ja\n");
      if (!strcmp(requested, "zh") || !strcmp(requested, "sbzr") || !strcmp(requested, "ja") || !strcmp(requested, "jaroomaji")) select_schema(api, session, schema);
    } else if (!strncmp(line, ":demo ", 6)) {
      const char *requested = line + 6;
      if (!strcmp(requested, "ja")) { strcpy(schema, "jaroomaji"); select_schema(api, session, schema); set_model_option(api, session, schema, 1); demo(api, session, schema); }
      else if (!strcmp(requested, "zh")) { strcpy(schema, "sbzr"); select_schema(api, session, schema); set_model_option(api, session, schema, 1); demo(api, session, schema); }
      else fprintf(stderr, "ERROR\tuse :demo zh or :demo ja\n");
    } else {
      process_input(api, session, line);
    }
    if (model_scored) puts("MODEL_STATUS\tSCORE_CONFIRMED: the model has actually scored a candidate batch.");
    printf("rime-test> ");
    fflush(stdout);
  }
  return 0;
}

int wmain(int argc, wchar_t **wargv) {
  if (argc != 5 && argc != 8) {
    fprintf(stderr, "usage: interactive: rime-model-smoke.exe RIME_DLL USER_DIR SHARED_DIR interactive\n");
    fprintf(stderr, "       one-shot:    rime-model-smoke.exe RIME_DLL USER_DIR SHARED_DIR SCHEMA INPUT OPTION ENABLED\n");
    return 2;
  }
  SetConsoleCP(CP_UTF8);
  SetConsoleOutputCP(CP_UTF8);
  char *args[8] = {0};
  for (int i = 1; i < argc; ++i) {
    args[i] = utf8_from_wide(wargv[i]);
    if (!args[i]) { fprintf(stderr, "ERROR\targument UTF-8 conversion failed at %d\n", i); return 3; }
  }
  HMODULE library = LoadLibraryW(wargv[1]);
  if (!library) { fprintf(stderr, "ERROR\tLoadLibrary(rime.dll) failed\twin32=%lu\n", (unsigned long)GetLastError()); return 10; }
  RimeApi *(*get_api)(void) = (RimeApi *(*)(void))GetProcAddress(library, "rime_get_api");
  if (!get_api) { fprintf(stderr, "ERROR\trime_get_api export not found\n"); FreeLibrary(library); return 11; }
  RimeApi *api = get_api();
  if (!api) { fprintf(stderr, "ERROR\trime_get_api returned null\n"); FreeLibrary(library); return 12; }
  const char *modules[] = {"default", "lua", NULL};
  RIME_STRUCT(RimeTraits, traits);
  traits.shared_data_dir = args[3]; traits.user_data_dir = args[2]; traits.app_name = "rime.windows.model.smoke"; traits.modules = modules; traits.min_log_level = 2;
  api->setup(&traits); api->initialize(&traits);
  RimeSessionId session = api->create_session();
  if (!session) { fprintf(stderr, "ERROR\tcreate_session failed\n"); api->finalize(); FreeLibrary(library); return 13; }
  int result = 0;
  if (argc == 5) {
    result = interactive(api, session);
  } else {
    if (!select_schema(api, session, args[4])) result = 14;
    else {
      int enabled = atoi(args[7]) != 0; set_model_option(api, session, args[4], enabled); puts("HOST_LOADED\trime.dll");
      if (!process_input(api, session, args[5])) result = 15; else commit_space(api, session);
    }
  }
  api->destroy_session(session); api->finalize(); FreeLibrary(library);
  for (int i = 1; i < argc; ++i) free(args[i]);
  return result;
}
