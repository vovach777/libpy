#ifndef _STDDEF_H
#define _STDDEF_H
#include "_types.h"
typedef long ptrdiff_t;
#ifndef __WCHAR_TYPE__
#define __WCHAR_TYPE__ int
#endif
#ifndef _WCHAR_T_DEFINED
#define _WCHAR_T_DEFINED
typedef __WCHAR_TYPE__ wchar_t;
#endif
/* C11 7.19: the most-aligned scalar type of py313-cpython-libpy. With long double ==
   double its alignment is 8 == the target MAX_ALIGN == the malloc() alignment. */
typedef struct {
    long long __max_align_ll;
    long double __max_align_ld;
} max_align_t;
#ifndef offsetof
#define offsetof(t, m) ((size_t)&((t *)0)->m)
#endif
#endif
