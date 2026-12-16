#include <stddef.h>
struct _api_s { char a; long b; };
_Static_assert(sizeof(size_t) == 8 && (size_t)-1 > 0, "size_t");
_Static_assert(sizeof(ptrdiff_t) == 8 && (ptrdiff_t)-1 < 0, "ptrdiff_t");
_Static_assert(offsetof(struct _api_s, b) >= 1, "offsetof");
void api_stddef(void) {
    void *p = NULL;
    (void)p;
}
