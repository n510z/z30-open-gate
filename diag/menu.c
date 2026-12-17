/* R23 PC diagnostic client. The host sink copies data synchronously to RAM.
 * No direct storage writes from menu/UI callbacks. No hardware probing. */
#include "wl_sdk.h"
#ifndef TEST_WITH_R23
WL_MOD_META(.mod_id="n510z.diag",.version=WL_VER(0,1),.min_core_api=8,
 .required_caps=WL_CORE_FLAG_MENU|WL_CORE_FLAG_SERVICES,.name="Z30 Diagnostics",.author="n510z");
typedef struct {
 uint32_t mode,w,h,num,den,stride,plane,slot,resize_w,resize_h,crop_w,crop_h,pyr1,pyr2;
} Plan;
typedef struct {uint32_t ver,bytes;const Plan *(*plan)(void);const volatile unsigned *flags,*running,*enabled,*clip,*spi_lines,*spi_start,*opens,*closes;} Ops;
#endif
typedef struct { Plan selected; uint32_t flags,running,enabled,clip,spi_lines,spi_start,opens,closes; } Sample;
typedef struct {uint32_t ver,bytes; int (*enqueue)(const Sample *sample);} Sink;
static const Ops *og;
static const Sink *sink;
#ifndef TEST_WITH_R23
#include "card.h"
#endif

static int snapshot(uint16_t id,uint32_t value,void *ctx){
    (void)ctx;
    if(id!=1||value||!og||!sink)return 0;
    const Plan *p=og->plan();
    if(!p||p->mode>2)return 0;
    Sample s={*p,*og->flags,*og->running,*og->enabled,*og->clip,*og->spi_lines,
              *og->spi_start,*og->opens,*og->closes};
    return sink->enqueue(&s);
}
static uint32_t status_value(uint16_t id,void *ctx){(void)id;(void)ctx;return 0;}
static const wl_menu_item_t actions[]={{WL_MENU_ACTION,0,1,"Save snapshot",NULL}};
static const wl_menu_page_t diagnostics={sizeof(wl_menu_page_t),NULL,1,actions,status_value,snapshot,NULL};
int wl_mod_init(const wl_core_api_t *api){
    og=wl_get_service(api,"n510z.og",3);
    sink=wl_get_service(api,"n510z.diag.host",1);
#ifndef TEST_WITH_R23
    if(!sink && virtual_board())sink=&deferred;
#endif
    if(!og||!sink||og->ver!=3||og->bytes<sizeof(Ops)||sink->ver!=1||sink->bytes<sizeof(Sink)||
       !sink->enqueue||!og->plan||!og->flags||!og->running||!og->enabled||!og->clip||
       !og->spi_lines||!og->spi_start||!og->opens||!og->closes){og=NULL;sink=NULL;return 0;}
#ifndef TEST_WITH_R23
    if(sink==&deferred&&!wl_register_tick(api,500,flush_sample,NULL))return 0;
#endif
    return wl_register_menu(api,&diagnostics);
}
