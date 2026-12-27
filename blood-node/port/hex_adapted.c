/* Mechanical adaptation of stock static int hex(char value): widened to int64_t,
 * character literals replaced by their ASCII byte values; domain 0..255. */
#include <stdint.h>
int64_t hex_byte(int64_t value)
{
    if (value >= 48 && value <= 57) return value - 48;
    if (value >= 97 && value <= 102) return value - 97 + 10;
    if (value >= 65 && value <= 70) return value - 65 + 10;
    return -1;
}
