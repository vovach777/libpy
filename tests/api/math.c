#include <math.h>
void api_math(void) {
    double (*p_sin)(double) = sin;
    double (*p_cos)(double) = cos;
    double (*p_tan)(double) = tan;
    double (*p_asin)(double) = asin;
    double (*p_acos)(double) = acos;
    double (*p_atan)(double) = atan;
    double (*p_atan2)(double, double) = atan2;
    double (*p_sinh)(double) = sinh;
    double (*p_cosh)(double) = cosh;
    double (*p_tanh)(double) = tanh;
    double (*p_exp)(double) = exp;
    double (*p_log)(double) = log;
    double (*p_log10)(double) = log10;
    double (*p_log2)(double) = log2;
    double (*p_pow)(double, double) = pow;
    double (*p_sqrt)(double) = sqrt;
    double (*p_fabs)(double) = fabs;
    double (*p_floor)(double) = floor;
    double (*p_ceil)(double) = ceil;
    double (*p_fmod)(double, double) = fmod;
    double (*p_hypot)(double, double) = hypot;
    double (*p_ldexp)(double, int) = ldexp;
    long double (*p_ldexpl)(long double, int) = ldexpl;
    double c = M_PI + M_E + HUGE_VAL + INFINITY + NAN;
    (void)p_sin; (void)p_cos; (void)p_tan; (void)p_asin; (void)p_acos;
    (void)p_atan; (void)p_atan2; (void)p_sinh; (void)p_cosh; (void)p_tanh;
    (void)p_exp; (void)p_log; (void)p_log10; (void)p_log2; (void)p_pow;
    (void)p_sqrt; (void)p_fabs; (void)p_floor; (void)p_ceil; (void)p_fmod;
    (void)p_hypot; (void)p_ldexp; (void)p_ldexpl; (void)c;
}
