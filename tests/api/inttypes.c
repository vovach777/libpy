#include <inttypes.h>
_Static_assert(sizeof(int8_t) == 1 && sizeof(uint64_t) == 8, "inttypes stdint");
_Static_assert(sizeof(intptr_t) == sizeof(void *), "intptr_t");
void api_inttypes(void) {}
