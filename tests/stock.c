/* Only called in a Unicorn sandbox. r points to a synthetic register frame. */
#include "og.c"
unsigned stock_probe(uint32_t *r) {
    if (choice || applied || active || driving || session || matched) return 0;
    ring(r, NULL);
    encoder(r, NULL);
    return 1;
}
