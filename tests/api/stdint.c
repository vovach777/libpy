#include <stdint.h>
_Static_assert(sizeof(int8_t) == 1 && sizeof(uint8_t) == 1, "8");
_Static_assert(sizeof(int16_t) == 2 && sizeof(uint16_t) == 2, "16");
_Static_assert(sizeof(int32_t) == 4 && sizeof(uint32_t) == 4, "32");
_Static_assert(sizeof(int64_t) == 8 && sizeof(uint64_t) == 8, "64");
_Static_assert(sizeof(int_least8_t) >= 1 && sizeof(int_least64_t) >= 8, "least");
_Static_assert(sizeof(int_fast8_t) >= 1 && sizeof(int_fast64_t) >= 8, "fast");
_Static_assert(sizeof(intptr_t) == sizeof(void *) && sizeof(uintptr_t) == sizeof(void *), "ptr");
_Static_assert(sizeof(intmax_t) >= 8 && sizeof(uintmax_t) >= 8, "max");
_Static_assert(INT8_MIN == -128 && UINT8_MAX == 255, "8 lim");
_Static_assert(INT32_MAX == 2147483647 && UINT32_MAX == 4294967295U, "32 lim");
_Static_assert(INT64_MAX == 9223372036854775807L && UINT64_MAX == 18446744073709551615UL, "64 lim");
_Static_assert(SIZE_MAX == UINT64_MAX, "SIZE_MAX");
void api_stdint(void) {
    int64_t x = INT64_C(1);
    uint64_t y = UINT64_C(1);
    (void)x; (void)y;
}
