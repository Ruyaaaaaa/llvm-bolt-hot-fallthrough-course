#include <errno.h>
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

extern uint64_t branch_kernel(uint64_t iterations, uint32_t mask, uint32_t seed);
extern uint64_t far_branch_kernel(uint64_t iterations, uint32_t mask,
                                  uint32_t seed);
extern uint64_t fallthrough_kernel(uint64_t iterations, uint32_t mask,
                                   uint32_t seed);
extern uint64_t protected_kernel(uint64_t iterations, uint32_t mask,
                                 uint32_t seed);

static uint32_t parse_u32(const char *text) {
  char *end = NULL;
  errno = 0;
  unsigned long long value = strtoull(text, &end, 10);
  if (*text < '0' || *text > '9' || end == text || *end != '\0' || errno ||
      value > UINT32_MAX) {
    fprintf(stderr, "Invalid unsigned integer: %s\n", text);
    exit(2);
  }
  return (uint32_t)value;
}

int main(int argc, char **argv) {
  if (argc != 5 || (strcmp(argv[1], "branch") && strcmp(argv[1], "far") &&
                    strcmp(argv[1], "fall") && strcmp(argv[1], "protected"))) {
    fprintf(stderr, "Usage: %s branch|far|fall|protected iterations mask seed\n",
            argv[0]);
    return 2;
  }
  const uint32_t iterations = parse_u32(argv[2]);
  const uint32_t mask = parse_u32(argv[3]);
  const uint32_t seed = parse_u32(argv[4]);
  if (!iterations || iterations > UINT32_MAX - seed) {
    fputs("Iterations must be positive and the counter must not wrap.\n",
          stderr);
    return 2;
  }
  uint64_t digest;
  if (!strcmp(argv[1], "branch"))
    digest = branch_kernel(iterations, mask, seed);
  else if (!strcmp(argv[1], "far"))
    digest = far_branch_kernel(iterations, mask, seed);
  else if (!strcmp(argv[1], "protected"))
    digest = protected_kernel(iterations, mask, seed);
  else
    digest = fallthrough_kernel(iterations, mask, seed);
  printf("%" PRIu64 "\n", digest);
  return 0;
}
