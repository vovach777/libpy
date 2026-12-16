#include <errno.h>
_Static_assert(EPERM > 0 && ENOENT > 0 && EIO > 0 && EBADF > 0, "errno macros");
_Static_assert(ENOMEM > 0 && EACCES > 0 && EEXIST > 0 && EINVAL > 0, "errno macros");
_Static_assert(EDOM > 0 && ERANGE > 0, "ISO C errno macros");
void api_errno(void) {
    int *(*p_errno_location)(void) = __errno_location;
    int *ep = &errno;
    (void)p_errno_location; (void)ep;
}
