#include <limits.h>
_Static_assert(CHAR_BIT == 8, "CHAR_BIT");
_Static_assert(SCHAR_MIN == -128 && SCHAR_MAX == 127 && UCHAR_MAX == 255, "char limits");
_Static_assert(SHRT_MIN == -32768 && SHRT_MAX == 32767 && USHRT_MAX == 65535, "short limits");
_Static_assert(INT_MAX == 2147483647 && INT_MIN < -2147483647 && UINT_MAX == 4294967295U, "int limits");
_Static_assert(LONG_MAX == 9223372036854775807L && LONG_MIN < 0, "long limits");
_Static_assert(ULONG_MAX == 18446744073709551615UL, "ULONG_MAX");
_Static_assert(LLONG_MAX == 9223372036854775807LL && LLONG_MIN < 0, "llong limits");
_Static_assert(ULLONG_MAX == 18446744073709551615ULL, "ULLONG_MAX");
_Static_assert(SIZE_MAX == 18446744073709551615UL, "SIZE_MAX");
void api_limits(void) {}
