
#ifndef __CPYAST_POSIX_TYPES
#define __CPYAST_POSIX_TYPES
typedef long time_t;
typedef long clock_t;
typedef long ssize_t;
typedef long off_t;
typedef long suseconds_t;
typedef int pid_t;
typedef unsigned int uid_t;
typedef unsigned int gid_t;
typedef unsigned int mode_t;
typedef unsigned int useconds_t;
#endif
#ifndef __CPYAST_SIZE_T
#define __CPYAST_SIZE_T
typedef unsigned long size_t;
#endif
#ifndef NULL
#define NULL ((void *)0)
#endif

char *index(const char *s, int c);
char *rindex(const char *s, int c);
int strcasecmp(const char *a, const char *b);
int strncasecmp(const char *a, const char *b, size_t n);
