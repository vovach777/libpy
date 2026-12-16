#ifndef _LIBPY_TYPES_H
#define _LIBPY_TYPES_H
#ifndef _SIZE_T_DEFINED
#define _SIZE_T_DEFINED
#ifndef __CPYAST_SIZE_T
#define __CPYAST_SIZE_T
typedef unsigned long size_t;
#endif
#endif
#ifndef NULL
#define NULL ((void *)0)
#endif
#endif

#if defined(__LIBPY_NEED_POSIX_TYPES) && !defined(__CPYAST_POSIX_TYPES)
#define __CPYAST_POSIX_TYPES
typedef long time_t;
typedef long clock_t;
typedef int clockid_t;
typedef long ssize_t;
typedef long off_t;
typedef long suseconds_t;
typedef int pid_t;
typedef unsigned int uid_t;
typedef unsigned int gid_t;
typedef unsigned int mode_t;
typedef unsigned int useconds_t;
#endif
