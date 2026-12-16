#ifndef _PCC_PY_STRINGS_H
#define _PCC_PY_STRINGS_H
#define __LIBPY_NEED_POSIX_TYPES
#include "_types.h"
char *index(const char *s, int c);
char *rindex(const char *s, int c);
int strcasecmp(const char *a, const char *b);
int strncasecmp(const char *a, const char *b, size_t n);
#endif
