#include <strings.h>
_Static_assert(sizeof(size_t) == 8, "size_t");
void api_strings(void) {
    char *(*p_index)(const char *, int) = index;
    char *(*p_rindex)(const char *, int) = rindex;
    int (*p_strcasecmp)(const char *, const char *) = strcasecmp;
    int (*p_strncasecmp)(const char *, const char *, size_t) = strncasecmp;
    (void)p_index; (void)p_rindex; (void)p_strcasecmp; (void)p_strncasecmp;
}
