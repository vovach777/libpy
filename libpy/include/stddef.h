#ifndef _STDDEF_H
#define _STDDEF_H
#include "_types.h"
typedef long ptrdiff_t;
#ifndef offsetof
#define offsetof(t, m) ((size_t)&((t *)0)->m)
#endif
#endif
