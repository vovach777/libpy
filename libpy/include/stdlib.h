#ifndef _PCC_PY_STDLIB_H
#define _PCC_PY_STDLIB_H
#include "_types.h"
#ifndef EXIT_SUCCESS
#define EXIT_SUCCESS 0
#define EXIT_FAILURE 1
#endif
void *malloc(size_t n);
void *calloc(size_t n, size_t sz);
void *realloc(void *p, size_t n);
void free(void *p);
void exit(int n);
void abort(void);
int atexit(void (*fn)(void));
int abs(int x);
long labs(long x);
long long llabs(long long x);
long atol(const char *s);
long long atoll(const char *s);
int atoi(const char *s);
long strtol(const char *s, char **endp, int base);
long long strtoll(const char *s, char **endp, int base);
double strtod(const char *s, char **endp);
float strtof(const char *s, char **endp);
long double strtold(const char *s, char **endp);
unsigned long strtoul(const char *s, char **endp, int base);
unsigned long long strtoull(const char *s, char **endp, int base);
char *getenv(const char *name);
char *realpath(const char *path, char *resolved_path);
void qsort(void *base, size_t nmemb, size_t size, int (*compar)(const void *, const void *));
#endif
