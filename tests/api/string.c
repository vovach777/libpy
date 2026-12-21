#include <string.h>
_Static_assert(sizeof(size_t) == 8 && (size_t)-1 > 0, "size_t");
void api_string(void) {
    void *np = NULL;
    size_t (*p_strlen)(const char *) = strlen;
    int (*p_strcmp)(const char *, const char *) = strcmp;
    int (*p_strncmp)(const char *, const char *, size_t) = strncmp;
    char *(*p_strchr)(const char *, int) = strchr;
    char *(*p_strstr)(const char *, const char *) = strstr;
    size_t (*p_strcspn)(const char *, const char *) = strcspn;
    char *(*p_strdup)(const char *) = strdup;
    void *(*p_memcpy)(void *restrict, const void *restrict, size_t) = memcpy;
    void *(*p_memset)(void *, int, size_t) = memset;
    char *(*p_strcpy)(char *restrict, const char *restrict) = strcpy;
    char *(*p_strcat)(char *restrict, const char *restrict) = strcat;
    char *(*p_strrchr)(const char *, int) = strrchr;
    char *(*p_strerror)(int) = strerror;
    void *(*p_memmove)(void *, const void *, size_t) = memmove;
    int (*p_memcmp)(const void *, const void *, size_t) = memcmp;
    void *(*p_memchr)(const void *, int, size_t) = memchr;
    char *(*p_strpbrk)(const char *, const char *) = strpbrk;
    (void)np;
    (void)p_strlen; (void)p_strcmp; (void)p_strncmp; (void)p_strchr;
    (void)p_strstr; (void)p_strcspn; (void)p_strdup; (void)p_memcpy;
    (void)p_memset; (void)p_strcpy; (void)p_strcat; (void)p_strrchr;
    (void)p_strerror; (void)p_memmove; (void)p_memcmp; (void)p_memchr; (void)p_strpbrk;
    {
        char *(*p_strncpy)(char *restrict, const char *restrict, size_t) = strncpy;
        char *(*p_strncat)(char *restrict, const char *restrict, size_t) = strncat;
        size_t (*p_strspn)(const char *, const char *) = strspn;
        char *(*p_strtok)(char *restrict, const char *restrict) = strtok;
        char *(*p_strndup)(const char *, size_t) = strndup;
        (void)p_strncpy; (void)p_strncat; (void)p_strspn; (void)p_strtok; (void)p_strndup;
    }
}
