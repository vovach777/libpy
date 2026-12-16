#include <fcntl.h>
_Static_assert(sizeof(mode_t) == 4, "mode_t");
_Static_assert(O_RDONLY == 0 && O_WRONLY == 1 && O_RDWR == 2, "O_ACCMODE");
_Static_assert(O_CREAT > 0 && O_EXCL > 0 && O_TRUNC > 0 && O_APPEND > 0 && O_NONBLOCK > 0, "O_flags");
void api_fcntl(void) {
    int (*p_open)(const char *, int, ...) = open;
    int (*p_creat)(const char *, mode_t) = creat;
    (void)p_open; (void)p_creat;
}
