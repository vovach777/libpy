#ifndef _PCC_PY_STDLIB_H
#define _PCC_PY_STDLIB_H
#ifndef _SIZE_T_DEFINED
#define _SIZE_T_DEFINED
typedef unsigned long size_t;
#endif
#define NULL 0
void *malloc(unsigned long n);
void *calloc(unsigned long n, unsigned long sz);
void *realloc(void *p, unsigned long n);
void free(void *p);
void exit(int n);
int atoi(char *s);
#endif
