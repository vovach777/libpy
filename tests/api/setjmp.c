#include <setjmp.h>
_Static_assert(sizeof(jmp_buf) > 0, "jmp_buf");
_Static_assert(sizeof(sigjmp_buf) > 0, "sigjmp_buf");
void api_setjmp(void) {
    int (*p_setjmp)(jmp_buf) = setjmp;
    int (*p__setjmp)(jmp_buf) = _setjmp;
    void (*p_longjmp)(jmp_buf, int) = longjmp;
    void (*p__longjmp)(jmp_buf, int) = _longjmp;
    int (*p_sigsetjmp)(sigjmp_buf, int) = sigsetjmp;
    void (*p_siglongjmp)(sigjmp_buf, int) = siglongjmp;
    (void)p_setjmp; (void)p__setjmp; (void)p_longjmp;
    (void)p__longjmp; (void)p_sigsetjmp; (void)p_siglongjmp;
}
