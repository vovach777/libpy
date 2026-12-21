#ifndef _PCC_PY_STDIO_H
#define _PCC_PY_STDIO_H
#include <stdarg.h>
#include "_types.h"
/* FILE* -- номер потока общего stdio-ядра crt/stdio.py (как в cpyast):
 * 1 stdin, 2 stdout, 3 stderr, fopen даёт 4 и дальше, 0 -- ошибка */
typedef struct _pcc_FILE FILE;
#ifndef stdin
#define stdin ((FILE *)1)
#endif
#ifndef stdout
#define stdout ((FILE *)2)
#endif
#ifndef stderr
#define stderr ((FILE *)3)
#endif
#ifndef EOF
#define EOF (-1)
#endif
#ifndef BUFSIZ
#define BUFSIZ 8192
#endif
#ifndef _IOFBF
#define _IOFBF 0
#define _IOLBF 1
#define _IONBF 2
#endif
#ifndef SEEK_SET
#define SEEK_SET 0
#define SEEK_CUR 1
#define SEEK_END 2
#endif
int printf(const char *fmt, ...);
int fprintf(FILE *f, const char *fmt, ...);
int sprintf(char *buf, const char *fmt, ...);
int snprintf(char *buf, size_t n, const char *fmt, ...);
int sscanf(const char *s, const char *fmt, ...);
int putchar(int c);
int getchar(void);
int puts(const char *s);
FILE *fopen(const char *name, const char *mode);
int fclose(FILE *f);
char *fgets(char *buf, int n, FILE *f);
int fputc(int c, FILE *f);
int putc(int c, FILE *f);
int fgetc(FILE *f);
int getc(FILE *f);
int ungetc(int c, FILE *f);
int fputs(const char *s, FILE *f);
size_t fread(void *p, size_t sz, size_t n, FILE *f);
size_t fwrite(const void *p, size_t sz, size_t n, FILE *f);
int fflush(FILE *f);
int setvbuf(FILE *f, char *buf, int mode, size_t size);
void setbuf(FILE *f, char *buf);
void setlinebuf(FILE *f);
int feof(FILE *f);
int ferror(FILE *f);
void clearerr(FILE *f);
int fseek(FILE *f, long off, int whence);
long ftell(FILE *f);
void rewind(FILE *f);
FILE *fdopen(int fd, const char *mode);
int vprintf(const char *fmt, va_list ap);
int vsprintf(char *buf, const char *fmt, va_list ap);
int vfprintf(FILE *f, const char *fmt, va_list ap);
int vsnprintf(char *buf, size_t n, const char *fmt, va_list ap);
int remove(const char *path);
#endif
