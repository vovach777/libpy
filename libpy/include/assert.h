
void __cpyast_assert_fail(const char *file, int line, const char *expr);
#define assert(e) ((e) ? (void)0 : __cpyast_assert_fail(__FILE__, __LINE__, #e))
