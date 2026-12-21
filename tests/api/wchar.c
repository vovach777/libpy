#include <wchar.h>
_Static_assert(sizeof(wchar_t) == 4 && (wchar_t)-1 < 0, "wchar_t");
_Static_assert(sizeof(wint_t) == 4 && (wint_t)-1 > 0, "wint_t");
_Static_assert(WEOF == (wint_t)-1, "WEOF");
void api_wchar(void) {
    mbstate_t st = { 0 };
    wchar_t s[] = L"ok";
    (void)st; (void)s;
}
