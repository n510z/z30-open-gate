/* Host unit test. Never call code which reads camera memory on the host. */
#include <assert.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#if UINTPTR_MAX != UINT32_MAX
#define _Static_assert(...)
#endif
#include "og.c"

int main(void) {
    assert(get(1, NULL) == 0);
    assert(!set(1, 3, NULL));
    for (unsigned n = 0; n < 3; ++n) {
        choice = n;
        const Plan *p = plan();
        assert(p->mode == n && get(1, NULL) == n);
        assert(p->w == (n == 2 ? 3216 : 3840));
        assert(p->h == (n == 1 ? 2560 : 2160));
        assert(p->num == (n == 2 ? 30000 : 25000));
        assert(p->den == (n == 2 ? 1001 : 1000));
        assert(p->stride >= p->w && p->plane >= p->h);
        assert(p->slot >= p->stride * p->plane * 3 / 2);
        assert((uint64_t)40 * p->slot <= yuv[1]);
        assert(yuv[4] + yuv[1] == imp[4]);
        assert(imp[4] + imp[1] <= old44[4] + old44[1]);
        volatile unsigned *guards[] = {&busy, &pending, &restore_due, &session, &rs_owned, &live, &clip};
        for (unsigned j = 0; j < sizeof guards / sizeof guards[0]; ++j) {
            *guards[j] = 1;
            assert(!set(1, (n + 1) % 3, NULL));
            assert(choice == n);
            *guards[j] = 0;
        }
    }
    puts("PASS R23 stock and two Open Gate plans, pool bounds, 21 blocked profile changes");
    return 0;
}
