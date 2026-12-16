#include <sys/types.h>
_Static_assert(sizeof(size_t) == 8 && (size_t)-1 > 0, "size_t");
_Static_assert(sizeof(ssize_t) == 8 && (ssize_t)-1 < 0, "ssize_t");
_Static_assert(sizeof(off_t) == 8 && (off_t)-1 < 0, "off_t");
_Static_assert(sizeof(time_t) == 8 && sizeof(clock_t) == 8, "time/clock");
_Static_assert(sizeof(clockid_t) == 4 && sizeof(pid_t) == 4, "clockid/pid");
_Static_assert(sizeof(uid_t) == 4 && sizeof(gid_t) == 4 && sizeof(mode_t) == 4, "uid/gid/mode");
_Static_assert(sizeof(useconds_t) == 4 && sizeof(suseconds_t) == 8, "useconds");
void api_sys_types(void) {}
