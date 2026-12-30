#include "tinyasr.h"
#include <stdio.h>
int main(int argc, char **argv) {
  char err[512] = {0};
  tinyasr_models *m =
      tinyasr_load_file(argv[1], "work/vad.onnx", err, sizeof err);
  if (!m) {
    fprintf(stderr, "%s", err);
    return 1;
  }
  for (unsigned i = 0; i < tinyasr_lang_count(m); i++)
    puts(tinyasr_lang(m, i));
  tinyasr_free(m);
}
