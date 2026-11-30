/*
 * Self-contained Rime deployer helper for macOS Fcitx5-Rime
 * Resolves Fcitx5-macOS specific symbols and triggers librime deployment.
 */
#include <dlfcn.h>
#include <stdio.h>
#include <stdlib.h>
#include <stdbool.h>

bool f5m_is_linear_layout = false;
bool f5m_is_vertical_lr = false;
bool f5m_is_vertical_rl = false;

typedef struct rime_traits_t {
  int data_size;
  const char* shared_data_dir;
  const char* user_data_dir;
  const char* distribution_name;
  const char* distribution_code_name;
  const char* distribution_version;
  const char* app_name;
  const char** modules;
  int min_log_level;
  const char* log_dir;
  const char* prebuilt_data_dir;
  const char* staging_dir;
} RimeTraits;

typedef struct rime_api_t {
  int data_size;
  void (*setup)(RimeTraits* traits);
  void (*set_notification_handler)(void* handler, void* context_object);
  void (*initialize)(RimeTraits* traits);
  void (*finalize)(void);
  bool (*start_maintenance)(bool full_check);
  bool (*is_maintenance_mode)(void);
  void (*join_maintenance_thread)(void);
  void (*deployer_initialize)(RimeTraits* traits);
  bool (*prebuild)(void);
  bool (*deploy)(void);
  bool (*deploy_schema)(const char* schema_file);
  bool (*deploy_config_file)(const char* file_name, const char* version_key);
  bool (*sync_user_data)(void);
} RimeApi;

int main(int argc, char **argv) {
  if (argc < 4) {
    fprintf(stderr, "Usage: %s <librime.so> <user_dir> <shared_dir>\n", argv[0]);
    return 1;
  }
  void *h = dlopen(argv[1], RTLD_NOW | RTLD_GLOBAL);
  if (!h) {
    fprintf(stderr, "dlopen error: %s\n", dlerror());
    return 1;
  }
  RimeApi *(*rime_get_api)(void) = dlsym(h, "rime_get_api");
  if (!rime_get_api) {
    fprintf(stderr, "rime_get_api not found\n");
    return 1;
  }
  RimeApi *r = rime_get_api();
  RimeTraits traits = {0};
  traits.data_size = sizeof(RimeTraits) - sizeof(traits.data_size);
  traits.user_data_dir = argv[2];
  traits.shared_data_dir = argv[3];
  traits.app_name = "rime.deploy";
  r->setup(&traits);
  r->deployer_initialize(&traits);
  int ok = r->deploy();
  r->finalize();
  return ok ? 0 : 1;
}
