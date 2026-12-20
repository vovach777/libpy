#ifndef _PCC_PY_UNISTD_H
#define _PCC_PY_UNISTD_H
#define __LIBPY_NEED_POSIX_TYPES
#include "_types.h"
#ifndef STDIN_FILENO
#define STDIN_FILENO 0
#define STDOUT_FILENO 1
#define STDERR_FILENO 2
#endif
#ifndef SEEK_SET
#define SEEK_SET 0
#define SEEK_CUR 1
#define SEEK_END 2
#endif
#ifndef F_OK
#define F_OK 0
#define X_OK 1
#define W_OK 2
#define R_OK 4
#endif
ssize_t write(int fd, const void *buf, size_t n);
ssize_t read(int fd, void *buf, size_t n);
int usleep(useconds_t us);
unsigned int sleep(unsigned int s);
pid_t getpid(void);
pid_t getppid(void);
uid_t getuid(void);
uid_t geteuid(void);
gid_t getgid(void);
int isatty(int fd);
int close(int fd);
off_t lseek(int fd, off_t off, int whence);
int unlink(const char *path);
int access(const char *path, int mode);
char *getcwd(char *buf, size_t size);
void _exit(int code);
ssize_t readlink(const char *path, char *buf, size_t bufsiz);
int execvp(const char *file, char *const argv[]);
#endif
