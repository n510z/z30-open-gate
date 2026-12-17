/* Offline capture simulator, no MMIO and no access to camera functions.
 * Inputs are the decoded S37 window, timing lines and an explicit training
 * label (Z50 S128 request number). No assumption that a Z30 sends that ID.
 * Return 0 for passthrough, 1 for matched test fixture, 2 for inconsistent data. */
#include <stdint.h>
typedef struct { uint16_t x,y,w,h,y2,tg; } Geometry;
int convert(Geometry *in, unsigned enable, unsigned label) {
    if (!enable || label!=5) return 0;
    if (in->x!=56 || in->y!=186 || in->w!=5600 || in->h!=3174 ||
        in->y2!=186 || in->tg!=3728) return 2;
    in->y=190;
    in->h=3780;
    in->y2=190;
    in->tg=3780;
    return 1;
}
