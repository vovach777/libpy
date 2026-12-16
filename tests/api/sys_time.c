#include <sys/time.h>
_Static_assert(sizeof(time_t) == 8 && sizeof(suseconds_t) == 8, "timeval types");
void api_sys_time(void) {
    struct timeval tv;
    time_t *p_sec = &tv.tv_sec;
    suseconds_t *p_usec = &tv.tv_usec;
    int (*p_gettimeofday)(struct timeval *restrict, void *restrict) = gettimeofday;
    (void)p_sec; (void)p_usec; (void)p_gettimeofday;
}
