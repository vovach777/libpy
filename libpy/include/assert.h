#undef assert
void __cpyast_assert_fail(const char *file, int line, const char *expr);
#ifdef NDEBUG
#define assert(ignore) ((void)0)
#else
#define assert(e) ((e) ? (void)0 : __cpyast_assert_fail(__FILE__, __LINE__, #e))
#endif
