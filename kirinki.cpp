#include "kirinki.h"
#include <string>
static kirinki_global_t *global_model;
static kirinki_110m_t *english;
static std::string output;
extern "C" int open_asr(const char *path, bool multilingual) {
  auto cfg = kirinki_config_default();
  cfg.num_threads = 4;
  cfg.load_edit_model = 0;
  cfg.apply_itn = 0;
  if (multilingual)
    return kirinki_global_open(path, &cfg, &global_model);
  return kirinki_110m_open(path, &cfg, &english);
}
extern "C" const char *recognize(const float *audio, size_t length,
                                 const char *language) {
  kirinki_result_t res{};
  kirinki_status_t rc;
  if (global_model) {
    auto opts = kirinki_global_options_default();
    opts.language = kirinki_language_from_code(language);
    opts.mode = KIRINKI_MODE_VERBATIM;
    rc =
        kirinki_global_transcribe_f32(global_model, audio, length, &opts, &res);
  } else {
    auto opts = kirinki_110m_options_default();
    opts.mode = KIRINKI_MODE_VERBATIM;
    opts.apply_itn = 0;
    rc = kirinki_110m_transcribe_f32(english, audio, length, &opts, &res);
  }
  if (rc != KIRINKI_OK)
    return nullptr;
  output = res.text ? res.text : "";
  kirinki_result_free(&res);
  return output.c_str();
}
