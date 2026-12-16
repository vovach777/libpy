#include <stdbool.h>
_Static_assert(__bool_true_false_are_defined == 1, "stdbool macro");
_Static_assert(true == 1 && false == 0, "true/false");
_Static_assert(sizeof(bool) == sizeof(_Bool), "bool");
void api_stdbool(void) {}
