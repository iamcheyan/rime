#include <rime_api.h>
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

static double elapsed(struct timespec a, struct timespec b) {
  return (b.tv_sec - a.tv_sec) * 1e3 + (b.tv_nsec - a.tv_nsec) / 1e6;
}

int main(int argc, char **argv) {
  if (argc != 4) return 2;
  const char *pace = getenv("RIME_REPLAY_INTERKEY_MS");
  long interkey_ms = 0;
  if (pace) {
    char *end;
    errno = 0;
    interkey_ms = strtol(pace, &end, 10);
    if (errno || end == pace || *end || interkey_ms < 0 || interkey_ms > 1000) return 2;
  }
  const char *refresh = getenv("RIME_REPLAY_REFRESH_MS");
  long refresh_ms = 0;
  if (refresh) {
    char *end;
    errno = 0;
    refresh_ms = strtol(refresh, &end, 10);
    if (errno || end == refresh || *end || refresh_ms < 1 || refresh_ms > 1000) return 2;
  }
  RIME_STRUCT(RimeTraits, traits);
  const char *modules[] = {"default", "lua", NULL};
  const char *grammar_modules[] = {"default", "lua", "octagram", NULL};
  traits.modules = getenv("RIME_REPLAY_OCTAGRAM") ? grammar_modules : modules;
  traits.user_data_dir = argv[1];
  traits.shared_data_dir = argv[2];
  traits.app_name = "rime.sbzr-nova-replay";
  traits.min_log_level = 2;
  RimeApi *r = rime_get_api();
  r->setup(&traits);
  r->initialize(&traits);
  RimeSessionId sid = r->create_session();
  if (!sid || !r->select_schema(sid, argv[3])) return 3;
  const int report_keys = getenv("RIME_REPLAY_KEY_TIMES") != NULL;
  const int report_composition = getenv("RIME_REPLAY_COMPOSITION_TRACE") != NULL;
  char line[1024];
  while (fgets(line, sizeof line, stdin)) {
    line[strcspn(line, "\r\n")] = 0;
    if (!strcmp(line, "@commit")) {
      RIME_STRUCT(RimeCommit, commit);
      r->process_key(sid, ' ', 0);
      if (r->get_commit(sid, &commit)) {
        printf("@commit\t%s\n", commit.text);
        r->free_commit(&commit);
      } else {
        puts("@commit\t");
      }
      fflush(stdout);
      continue;
    }
    r->clear_composition(sid);
    if (!strncmp(line, "@schema ", 8)) {
      char id[128];
      if (!r->select_schema(sid, line + 8) || !r->get_current_schema(sid, id, sizeof id)
          || strcmp(id, line + 8)) return 6;
      printf("@schema\t%s\n", id);
    } else if (!strcmp(line, "@toggle")) {
      char id[128];
      if (!r->get_current_schema(sid, id, sizeof id)) return 6;
      r->process_key(sid, 0xffc5, 5); // Ctrl+Shift+F8
      const char *option = !strcmp(id, "sbzz") ? "sbzz_nova_on" : "sbzr_nova_on";
      printf("@toggle\t%d\n", r->get_option(sid, option));
    } else if (!strcmp(line, "@jp-key-toggle")) {
      r->process_key(sid, 'j', 5); // Ctrl+Shift+J
      printf("@jp-key-toggle\t%d\n", r->get_option(sid, "jp_gpt2_on"));
    } else if (!strcmp(line, "@jp-toggle")) {
      int enabled = !r->get_option(sid, "jp_gpt2_on");
      r->set_option(sid, "jp_gpt2_on", enabled);
      printf("@jp-toggle\t%d\n", enabled);
    } else if (!strcmp(line, "@jp")) {
      char id[128];
      r->process_key(sid, '.', 4);
      r->get_current_schema(sid, id, sizeof id);
      printf("%s\t%s", line, id);
      r->process_key(sid, ',', 4);
      r->get_current_schema(sid, id, sizeof id);
      printf("\t%s\n", id);
    } else {
      double max_ms = 0;
      for (const unsigned char *p = (unsigned char*)line; *p; ++p) {
        if (interkey_ms && p != (unsigned char*)line) {
          struct timespec delay = {interkey_ms / 1000, (interkey_ms % 1000) * 1000000};
          while (nanosleep(&delay, &delay) && errno == EINTR) {}
        }
        struct timespec a, b;
        clock_gettime(CLOCK_MONOTONIC, &a);
        r->process_key(sid, *p, 0);
        clock_gettime(CLOCK_MONOTONIC, &b);
        double ms = elapsed(a, b);
        if (ms > max_ms) max_ms = ms;
        if (report_composition) {
          const char *raw = r->get_input(sid);
          RIME_STRUCT(RimeCommit, commit);
          int committed = r->get_commit(sid, &commit);
          if (committed) r->free_commit(&commit);
          fprintf(stderr, "composition\t%zu\t%zu\t%d\n", (size_t)(p - (const unsigned char *)line + 1),
                  raw ? strlen(raw) : 0, committed);
        }
        if (report_keys) fprintf(stderr, "key-ms\t%.6f\n", ms);
      }
      char id[128];
      if (refresh_ms && r->get_current_schema(sid, id, sizeof id) && !strcmp(id, "jaroomaji")) {
        const char *raw = r->get_input(sid);
        if (raw && !strcmp(raw, line) && r->get_caret_pos(sid) == strlen(line)) {
          struct timespec delay = {refresh_ms / 1000, (refresh_ms % 1000) * 1000000};
          while (nanosleep(&delay, &delay) && errno == EINTR) {}
          if (!r->set_input(sid, line)) return 5;
        }
      }
      printf("%s\t%.3f", line, max_ms);
      if (getenv("RIME_REPLAY_SPACE_COMMIT")) {
        // Do not inspect candidates first: that can trigger lazy computation
        // and give a timed-out scorer extra time before the actual commit.
        struct timespec a, b;
        RIME_STRUCT(RimeCommit, commit);
        clock_gettime(CLOCK_MONOTONIC, &a);
        r->process_key(sid, ' ', 0);
        clock_gettime(CLOCK_MONOTONIC, &b);
        printf("\t%.6f", elapsed(a, b));
        if (r->get_commit(sid, &commit)) {
          printf("\t%s", commit.text);
          r->free_commit(&commit);
        } else {
          printf("\t");
        }
        puts("");
        fflush(stdout);
        continue;
      }
      RimeCandidateListIterator it;
      if (r->candidate_list_begin(sid, &it)) {
        for (int i=0; i<30 && r->candidate_list_next(&it); i++) {
          printf("\t%s", it.candidate.text);
          if (getenv("RIME_REPLAY_COMMENTS")) printf("〔%s〕", it.candidate.comment ? it.candidate.comment : "");
        }
        r->candidate_list_end(&it);
      }
      puts("");
    }
    fflush(stdout);
  }
  r->destroy_session(sid);
  r->finalize();
}
