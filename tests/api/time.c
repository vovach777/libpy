#include <time.h>
_Static_assert(sizeof(size_t) == 8 && sizeof(time_t) == 8 && sizeof(clock_t) == 8, "time types");
_Static_assert(sizeof(clockid_t) == 4, "clockid_t");
_Static_assert(CLOCKS_PER_SEC == 1000000L, "CLOCKS_PER_SEC");
_Static_assert(CLOCK_REALTIME == 0 && CLOCK_MONOTONIC == 1, "CLOCK_*");
void api_time(void) {
    /* C11 7.27.1: all 9 standard struct tm members must have type int */
    struct tm t;
    int *m0 = &t.tm_sec; int *m1 = &t.tm_min; int *m2 = &t.tm_hour;
    int *m3 = &t.tm_mday; int *m4 = &t.tm_mon; int *m5 = &t.tm_year;
    int *m6 = &t.tm_wday; int *m7 = &t.tm_yday; int *m8 = &t.tm_isdst;
    struct timespec ts;
    time_t *ts_sec = &ts.tv_sec;
    long *ts_nsec = &ts.tv_nsec;
    time_t (*p_time)(time_t *) = time;
    clock_t (*p_clock)(void) = clock;
    double (*p_difftime)(time_t, time_t) = difftime;
    struct tm *(*p_localtime)(const time_t *) = localtime;
    struct tm *(*p_gmtime)(const time_t *) = gmtime;
    struct tm *(*p_localtime_r)(const time_t *restrict, struct tm *restrict) = localtime_r;
    struct tm *(*p_gmtime_r)(const time_t *restrict, struct tm *restrict) = gmtime_r;
    time_t (*p_mktime)(struct tm *) = mktime;
    char *(*p_asctime)(const struct tm *) = asctime;
    char *(*p_ctime)(const time_t *) = ctime;
    size_t (*p_strftime)(char *restrict, size_t, const char *restrict, const struct tm *restrict) = strftime;
    int (*p_nanosleep)(const struct timespec *, struct timespec *) = nanosleep;
    int (*p_clock_gettime)(clockid_t, struct timespec *) = clock_gettime;
    (void)m0; (void)m1; (void)m2; (void)m3; (void)m4; (void)m5; (void)m6; (void)m7; (void)m8;
    (void)ts_sec; (void)ts_nsec;
    (void)p_time; (void)p_clock; (void)p_difftime; (void)p_localtime;
    (void)p_gmtime; (void)p_localtime_r; (void)p_gmtime_r; (void)p_mktime;
    (void)p_asctime; (void)p_ctime; (void)p_strftime; (void)p_nanosleep;
    (void)p_clock_gettime;
}
