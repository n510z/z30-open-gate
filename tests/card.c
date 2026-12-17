/* Virtual SD failures. Only memory is written. */
#include <string.h>
#include <stdint.h>
#include <assert.h>
#include <stddef.h>
#include <stdio.h>
#if UINTPTR_MAX != UINT32_MAX
#define _Static_assert(...)
#endif
#define HOST_CARD
static int stage,writes,closed,cleaned;
static uint8_t received[88];
static int virtual_board(void){return stage!=6;}
static void card_path(void *obj,const char *path){assert(!strcmp(path,"A:\\Z30\\Z30TEST.BIN"));(void)obj;}
static uint32_t card_open(uint32_t *obj,uint32_t mode,uint32_t unused){
    assert(mode==0x301 && !unused);
    if(stage!=1)obj[2]=23;
    return stage==1||stage==2?0x0437ffff:0x04370080;
}
static void card_fd_close(uint32_t fd){assert(fd==23);closed++;}
static void card_clean(void *data,uint32_t size){assert(data&&size==88);cleaned++;}
static uint32_t card_write(uint32_t fd,const void *data,uint32_t size,uint32_t *done){
    assert(cleaned==1&&fd==23&&size==sizeof received);
    memcpy(received,data,size);
    *done=size-(stage==3);
    writes++;
    return stage==4;
}
static uint32_t card_close(uint32_t *o){card_fd_close(o[2]);return stage==5?0:0x04370080;}
#include "../diag/menu.c"
static const Plan profile={1,3840,2560,25000,1000};
static const Plan *current(void){return &profile;}
static unsigned running,idle;
static const Ops sim={3,sizeof(Ops),current,&idle,&running,&idle,&idle,&idle,&idle,&idle,&idle};
static const void *get(uint32_t hash,uint32_t ver){
    return ver==3 && hash==wl_fnv1a_32("n510z.og")?&sim:NULL;
}
static wl_tick_fn_t callback;
static int tick(uint32_t ms,wl_tick_fn_t fn,void *ctx){assert(ms==500&&!ctx);callback=fn;return 1;}
static int reg(const wl_menu_page_t *p){return p==&diagnostics;}
int main(void){
    wl_core_api_t a={.api_version=8,.core_flags=1007,.size=sizeof(a),.get_service=get,.register_menu=reg,.register_tick=tick};
    assert(wl_mod_init(&a)&&callback);
    for(stage=0;stage<6;stage++){
        writes=closed=cleaned=0;
        assert(diagnostics.set(1,0,NULL)&&!diagnostics.set(1,0,NULL));
        assert(!writes);
        running=1;callback(NULL);assert(ready&&!writes&&!closed);
        running=0;callback(NULL);assert(!ready);
        assert(closed==(stage!=1));
        assert(writes==(stage==0||stage>=3));
        assert(last_write==(stage==0?1:stage<=2?-1:stage<=4?-2:-3));
        if(!stage)assert(!memcmp(received,&profile,sizeof profile));
    }
    assert(!wl_mod_init(&a));
    puts("PASS virtual SD: deferred snapshot, busy, open, fd cleanup, short write, failure, close, wrong board");
}

