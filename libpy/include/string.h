#ifndef _PCC_PY_STRING_H
#define _PCC_PY_STRING_H
#include "_types.h"
size_t strlen(const char *s);
int strcmp(const char *a, const char *b);
int strncmp(const char *a, const char *b, size_t n);
char *strchr(const char *s, int c);
char *strstr(const char *h, const char *n);
size_t strcspn(const char *s, const char *set);
char *strdup(const char *s);
void *memcpy(void *d, const void *s, size_t n);
void *memset(void *d, int c, size_t n);
char *strcpy(char *d, const char *s);
char *strcat(char *d, const char *s);
char *strrchr(const char *s, int c);
char *strerror(int errnum);
void *memmove(void *d, const void *s, size_t n);
int memcmp(const void *a, const void *b, size_t n);
void *memchr(const void *s, int c, size_t n);
char *strpbrk(const char *s, const char *accept);
char *strncpy(char *d, const char *s, size_t n);
char *strncat(char *d, const char *s, size_t n);
size_t strspn(const char *s, const char *accept);
char *strtok(char *s, const char *delim);
char *strndup(const char *s, size_t n);
#endif
