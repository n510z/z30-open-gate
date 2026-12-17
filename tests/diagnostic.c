/* Exercise the menu against the R23 service and simulated file queue. */
#include <stdio.h>
#include <stdint.h>
#include <assert.h>
#include <stddef.h>
#if UINTPTR_MAX != UINT32_MAX
#define _Static_assert(...)
#endif
#define wl_mod_init og_init
#include "og.c"
#undef wl_mod_init
#define TEST_WITH_R23
#include "../diag/menu.c"
static Sample samples[3];
static unsigned count,connected;
static int enqueue(const Sample *s){
    if(count>=3)return 0;
    samples[count++]=*s;
    return 1;
}
static const Sink writer={1,sizeof(Sink),enqueue};
static const void *service(uint32_t hash,uint32_t ver){
    if(ver==3 && hash==wl_fnv1a_32("n510z.og"))return &ops;
    if(connected && ver==1 && hash==wl_fnv1a_32("n510z.diag.host"))return &writer;
    return NULL;
}
static int reg(const wl_menu_page_t *p){return p==&diagnostics && p->item_count==1;}
int main(void){
    wl_core_api_t api={.size=sizeof(api),.api_version=8,.core_flags=1007,.get_service=service,.register_menu=reg};
    assert(!wl_mod_init(&api));
    connected=1;
    assert(wl_mod_init(&api));
    assert(!diagnostics.set(2,0,NULL));
    assert(!diagnostics.set(1,1,NULL));
    for(choice=0;choice<3;choice++) assert(diagnostics.set(1,0,NULL));
    choice=0;
    assert(!diagnostics.set(1,0,NULL));
    for(unsigned k=0;k<3;k++){
        Sample s=samples[k];
        Plan p=s.selected;
        assert(p.mode==k && !s.enabled && !s.running);
        printf("PLAN %u %u %u %u %u %u %u %u %u %u %u %u %u %u %u %u %u %u %u %u %u %u\n",
          p.mode,p.w,p.h,p.num,p.den,p.stride,p.plane,p.slot,p.resize_w,p.resize_h,p.crop_w,p.crop_h,
          p.pyr1,p.pyr2,s.flags,s.running,s.enabled,s.clip,s.spi_lines,s.spi_start,s.opens,s.closes);
    }
    puts("PASS Save snapshot / no sink / unknown action / queue full");
}
