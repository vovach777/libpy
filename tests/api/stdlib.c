#include <stdlib.h>
_Static_assert(sizeof(size_t) == 8 && (size_t)-1 > 0, "size_t");
_Static_assert(EXIT_SUCCESS == 0 && EXIT_FAILURE != 0, "EXIT macros");
void api_stdlib(void) {
    void *np = NULL;
    void *(*p_malloc)(size_t) = malloc;
    void *(*p_calloc)(size_t, size_t) = calloc;
    void *(*p_realloc)(void *, size_t) = realloc;
    void (*p_free)(void *) = free;
    void (*p_exit)(int) = exit;
    int (*p_atoi)(const char *) = atoi;
    long (*p_strtol)(const char *restrict, char **restrict, int) = strtol;
    long long (*p_strtoll)(const char *restrict, char **restrict, int) = strtoll;
    double (*p_strtod)(const char *restrict, char **restrict) = strtod;
    unsigned long (*p_strtoul)(const char *restrict, char **restrict, int) = strtoul;
    unsigned long long (*p_strtoull)(const char *restrict, char **restrict, int) = strtoull;
    char *(*p_getenv)(const char *) = getenv;
    char *(*p_realpath)(const char *restrict, char *restrict) = realpath;
    void (*p_qsort)(void *, size_t, size_t, int (*)(const void *, const void *)) = qsort;
    (void)np;
    (void)p_malloc; (void)p_calloc; (void)p_realloc; (void)p_free;
    (void)p_exit; (void)p_atoi; (void)p_strtol; (void)p_strtoll;
    (void)p_strtod; (void)p_strtoul; (void)p_strtoull; (void)p_getenv;
    (void)p_realpath; (void)p_qsort;
    {
        void (*p_abort)(void) = abort;
        int (*p_atexit)(void (*)(void)) = atexit;
        int (*p_abs)(int) = abs;
        long (*p_labs)(long) = labs;
        long long (*p_llabs)(long long) = llabs;
        long (*p_atol)(const char *) = atol;
        long long (*p_atoll)(const char *) = atoll;
        (void)p_abort; (void)p_atexit; (void)p_abs; (void)p_labs; (void)p_llabs;
        (void)p_atol; (void)p_atoll;
    }
}
