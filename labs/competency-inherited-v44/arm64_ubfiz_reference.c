/* AArch64 UBFIZ Wd, Wn, #lo, #width. Input rows: x lo width (decimal). */
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>

static int decimal(const char **cursor, uint32_t *value)
{
    const char *p = *cursor;
    uint32_t n = 0;
    if (*p < '0' || *p > '9')
        return 0;
    do {
        uint32_t d = (uint32_t)(*p++ - '0');
        if (n > (UINT32_MAX - d) / 10u)
            return 0;
        n = n * 10u + d;
    } while (*p >= '0' && *p <= '9');
    *value = n;
    *cursor = p;
    return 1;
}

static int run_row(const char *p)
{
    uint32_t x, lo, width;
    uint32_t *fields[] = {&x, &lo, &width};
    for (unsigned i = 0; i < 3; ++i) {
        while (*p == ' ' || *p == '\t')
            ++p;
        if (!decimal(&p, fields[i]))
            return 0;
    }
    while (*p == ' ' || *p == '\t')
        ++p;
    if (*p == '\r')
        ++p;
    if (*p || lo >= 32 || width == 0 || width > 32 - lo)
        return 0;

    /* Copy one low bit at a time. Every destination index is at most 31. */
    uint32_t result = 0;
    for (uint32_t i = 0; i < width; ++i) {
        if (x % 2u)
            result |= UINT32_C(1) << (lo + i);
        x /= 2u;
    }
    return printf("%" PRIu32 "\n", result) >= 0;
}

int main(void)
{
    char row[128];
    size_t used = 0;
    int c;
    while ((c = getchar()) != EOF) {
        if (c == '\n') {
            row[used] = '\0';
            if (!run_row(row))
                return EXIT_FAILURE;
            used = 0;
        } else {
            if (c == 0 || c > 127 || used == sizeof row - 1)
                return EXIT_FAILURE;
            row[used++] = (char)c;
        }
    }
    row[used] = '\0';
    if (ferror(stdin) || (used && !run_row(row)) || fflush(stdout) == EOF)
        return EXIT_FAILURE;
    return EXIT_SUCCESS;
}
