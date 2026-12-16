#include <stdarg.h>
int api_stdarg(int n, ...) {
    va_list ap, cp;
    va_start(ap, n);
    va_copy(cp, ap);
    int v = va_arg(cp, int);
    va_end(cp);
    va_end(ap);
    return v;
}
