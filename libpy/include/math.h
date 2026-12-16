#ifndef _PCC_PY_MATH_H
#define _PCC_PY_MATH_H
/* libm цели python: обёртки над math Питона с семантикой C
 * (NaN/inf вместо исключений), см. emit_runtime в cc2/cc2.python.c */
#ifndef M_PI
#define M_PI 3.14159265358979323846
#endif
#ifndef M_E
#define M_E 2.7182818284590452354
#endif
#ifndef HUGE_VAL
#define HUGE_VAL (1e300*1e300)
#endif
#ifndef INFINITY
#define INFINITY (1e300*1e300)
#endif
#ifndef NAN
#define NAN (INFINITY-INFINITY)
#endif
double sin(double x);
double cos(double x);
double tan(double x);
double asin(double x);
double acos(double x);
double atan(double x);
double atan2(double y, double x);
double sinh(double x);
double cosh(double x);
double tanh(double x);
double exp(double x);
double log(double x);
double log10(double x);
double log2(double x);
double pow(double x, double y);
double sqrt(double x);
double fabs(double x);
double floor(double x);
double ceil(double x);
double fmod(double x, double y);
double hypot(double x, double y);
double ldexp(double x, int e);
long double ldexpl(long double x, int e);
#endif
