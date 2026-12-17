/* Offline host unit test. Only skip the SDK's 32-bit layout assertions on a 64-bit PC. */
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <stdint.h>
#include <stddef.h>
#if UINTPTR_MAX != UINT32_MAX
#define _Static_assert(...)
#endif
#include "guides.c"
static int live=1,calls;
static int is_live(void){return live;}
static void rect(int32_t x,int32_t y,int32_t w,int32_t h,uint32_t c){
 assert(x>=0 && y>=0 && w>0 && h>0 && x+w<=720 && y+h<=480 && c!=0);calls++;
}
static const wl_camera_ops_t cam={.version=1,.size=sizeof(cam),.is_photo_liveview=is_live};
static const wl_draw_ops_t dr={.version=1,.size=sizeof(dr),.fill_rect=rect};
static const void *service(uint32_t hash,uint32_t ver){
 if(ver!=1)return NULL;
 if(hash==wl_fnv1a_32("wl.draw"))return &dr;
 if(hash==wl_fnv1a_32("wl.camera"))return &cam;
 return NULL;
}
static int reg(const wl_menu_page_t *p){return p==&page && p->item_count==4;}
static int overlay(uint32_t prio,wl_overlay_fn_t fn,void *ctx){return prio==50 && fn==paint && !ctx;}
int main(void){
 wl_core_api_t a={.size=sizeof(a),.api_version=8,.core_flags=1007,.get_service=service,.register_menu=reg,.register_overlay=overlay};
 assert(wl_mod_init(&a));
 paint(NULL);assert(!calls);
 assert(!set(1,8,NULL)&&!set(2,4,NULL)&&!set(3,3,NULL));
 for(unsigned i=0;i<10;i++){
  assert(set(1,i<6?i+1:7,NULL));assert(set(2,i<6?0:i-6,NULL));
  calls=0;paint(NULL);assert(calls==shapes[i].count&&calls>0);
  live=0;calls=0;paint(NULL);assert(!calls);live=1;
 }
 assert(set(4,0,NULL));assert(set(3,1,NULL));paint(NULL);assert(calls==48);
 calls=0;assert(set(3,2,NULL));paint(NULL);assert(calls==16);
 calls=0;assert(set(4,0,NULL));paint(NULL);assert(!calls);
 puts("PASS: 10 guide positions, 2 test patterns, invalid selections, reset, live-view guard; host mocks");
 return 0;
}
