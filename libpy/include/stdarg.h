#ifndef _STDARG_H
#define _STDARG_H
typedef __builtin_va_list va_list;
#ifndef va_start
#define va_start(ap, last) __builtin_va_start((ap), last)
#endif
#ifndef va_arg
#define va_arg(ap, type) __builtin_va_arg((ap), type)
#endif
#ifndef va_end
#define va_end(ap) __builtin_va_end((ap))
#endif
#ifndef va_copy
#define va_copy(d, s) __builtin_va_copy((d), (s))
#endif
#endif
