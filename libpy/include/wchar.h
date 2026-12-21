#ifndef _LIBPY_WCHAR_H
#define _LIBPY_WCHAR_H
/* C11 7.29: the types and macros of py313-cpython-libpy (wchar_t is a 32-bit int, as
   L"" literals of the compiler).  The wide-character functions are not in LibPy yet. */
#include "_types.h"
#include <stddef.h>
#ifndef _WINT_T_DEFINED
#define _WINT_T_DEFINED
typedef unsigned int wint_t;
#endif
typedef struct { unsigned __state; } mbstate_t;
#ifndef WEOF
#define WEOF ((wint_t)-1)
#endif
#ifndef WCHAR_MIN
#define WCHAR_MIN (-2147483647 - 1)
#define WCHAR_MAX 2147483647
#endif
#endif
