#include <ctype.h>
void api_ctype(void) {
    int (*p_isalpha)(int) = isalpha;
    int (*p_isdigit)(int) = isdigit;
    int (*p_isalnum)(int) = isalnum;
    (void)p_isalpha; (void)p_isdigit; (void)p_isalnum;
}
