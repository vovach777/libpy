#include <assert.h>
void api_assert(void) {
    void (*p_assert_fail)(const char *, int, const char *) = __cpyast_assert_fail;
    (void)p_assert_fail;
    assert(1);
}
#define NDEBUG
#include <assert.h>
void api_assert_ndebug(void) {
    assert(0);
}
