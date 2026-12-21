#include <ctype.h>
void api_ctype(void) {
    int (*p_isalpha)(int) = isalpha;
    int (*p_isdigit)(int) = isdigit;
    int (*p_isalnum)(int) = isalnum;
    int (*p_isspace)(int) = isspace, (*p_isupper)(int) = isupper, (*p_islower)(int) = islower;
    int (*p_isxdigit)(int) = isxdigit, (*p_isprint)(int) = isprint, (*p_ispunct)(int) = ispunct;
    int (*p_tolower)(int) = tolower, (*p_toupper)(int) = toupper;
    (void)p_isalpha; (void)p_isdigit; (void)p_isalnum;
    (void)p_isspace; (void)p_isupper; (void)p_islower; (void)p_isxdigit;
    (void)p_isprint; (void)p_ispunct; (void)p_tolower; (void)p_toupper;
}
