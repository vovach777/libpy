#include <unistd.h>
_Static_assert(STDIN_FILENO == 0 && STDOUT_FILENO == 1 && STDERR_FILENO == 2, "STD*_FILENO");
_Static_assert(SEEK_SET == 0 && SEEK_CUR == 1 && SEEK_END == 2, "SEEK_*");
_Static_assert(F_OK == 0 && X_OK == 1 && W_OK == 2 && R_OK == 4, "*_OK");
void api_unistd(void) {
    ssize_t (*p_write)(int, const void *, size_t) = write;
    ssize_t (*p_read)(int, void *, size_t) = read;
    int (*p_usleep)(useconds_t) = usleep;
    unsigned int (*p_sleep)(unsigned int) = sleep;
    pid_t (*p_getpid)(void) = getpid;
    pid_t (*p_getppid)(void) = getppid;
    uid_t (*p_getuid)(void) = getuid;
    uid_t (*p_geteuid)(void) = geteuid;
    gid_t (*p_getgid)(void) = getgid;
    int (*p_isatty)(int) = isatty;
    int (*p_close)(int) = close;
    off_t (*p_lseek)(int, off_t, int) = lseek;
    int (*p_unlink)(const char *) = unlink;
    int (*p_access)(const char *, int) = access;
    char *(*p_getcwd)(char *, size_t) = getcwd;
    void (*p__exit)(int) = _exit;
    ssize_t (*p_readlink)(const char *, char *, size_t) = readlink;
    int (*p_execvp)(const char *, char *const[]) = execvp;
    (void)p_write; (void)p_read; (void)p_usleep; (void)p_sleep;
    (void)p_getpid; (void)p_getppid; (void)p_getuid; (void)p_geteuid;
    (void)p_getgid; (void)p_isatty; (void)p_close; (void)p_lseek;
    (void)p_unlink; (void)p_access; (void)p_getcwd; (void)p__exit; (void)p_readlink; (void)p_execvp;
}
