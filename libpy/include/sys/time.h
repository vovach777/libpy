#ifndef _PCC_PY_SYS_TIME_H
#define _PCC_PY_SYS_TIME_H
#define __LIBPY_NEED_POSIX_TYPES
#include "../_types.h"
struct timeval { time_t tv_sec; suseconds_t tv_usec; };
struct timezone { int tz_minuteswest; int tz_dsttime; };
int gettimeofday(struct timeval *tv, void *tz);
#endif
