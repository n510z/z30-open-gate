/* SPDX-License-Identifier: GPL-3.0-or-later
 * Isolated development build. One user project test cartridge, no commercial assets.
 * Frame scheduling and drawing on different SDK buses with a revocable image lease. */
#include "wl_sdk.h"
WL_MOD_META(.mod_id="n510z.dendy",.version=WL_VER(0,1),.min_core_api=6,
 .required_caps=WL_CORE_FLAG_DRAW|WL_CORE_FLAG_OVERLAY|WL_CORE_FLAG_MENU|WL_CORE_FLAG_SERVICES|WL_CORE_FLAG_LEASE|WL_CORE_FLAG_TICK_BUS,
 .name="N510Z Dendy Lab",.author="n510z");
#define ROM_BYTES 24592u
typedef struct { nes_t machine; uint8_t rom[ROM_BYTES+1]; uint32_t pixels[NES_W*NES_H+64]; } Session;
static const wl_core_api_t *core;
static const wl_camera_ops_t *cam;
static const wl_draw_ops_t *draw;
static const wl_file_ops_t *file;
static wl_lease_t *lease;
static volatile uint32_t mode,reload,shown,gen,failed;
static const char *const ctl[]={"Off","Left / Right","A / B","Start / Select"};
static const wl_menu_item_t items[]={
 {WL_MENU_CHOICE,4,1,"Dendy test",ctl},{WL_MENU_ACTION,0,2,"Reset",NULL},{WL_MENU_ACTION,0,3,"Stop",NULL}};
static uint32_t get(uint16_t id,void *ctx){(void)ctx;return id==1?mode:0;}
static int set(uint16_t id,uint32_t v,void *ctx){
 (void)ctx;
 if(id==1&&v<4){if(!mode||!v)reload=1;mode=v;}
 else if(id==2){reload=1;if(!mode)mode=1;}
 else if(id==3){mode=0;reload=1;}
 else return 0;
 failed=0;return 1;
}
static const wl_menu_page_t page={sizeof(wl_menu_page_t),NULL,3,items,get,set,NULL};
static uint32_t *pixels(Session *s){return (uint32_t*)(((uintptr_t)s->pixels+255)&~255u);}
static int read_cart(Session *s){
 uint32_t got=0,total=0;
 uint8_t *packed=(uint8_t*)s->pixels;
 if(!file->read("A:\\Z30\\MODS\\TEST.RLE",packed,4096,&got)||got!=952)return 0;
 for(uint32_t i=0;i<got;i+=2){
   unsigned count=packed[i];
   if(!count||count>ROM_BYTES-total)return 0;
   while(count--)s->rom[total++]=packed[i+1];
 }
 if(total!=ROM_BYTES)return 0;
 uint32_t sum=2166136261u;
 for(unsigned i=0;i<total;i++)sum=(sum^s->rom[i])*16777619u;
 return sum==CART_FNV;
}
static void advance(void *ctx){
 (void)ctx;
 uint32_t m=mode;
 if(!m){if(shown){shown=0;core->lease_free(lease);}return;}
 if(failed||!cam->is_photo_liveview())return;
 Session *s=core->lease_acquire(lease);
 if(!s)return;
 if(reload||gen!=lease->generation||!shown){
   shown=0;
   if(!read_cart(s)||nes_load(&s->machine,s->rom,ROM_BYTES)){
     failed=1;core->lease_release(lease);core->lease_free(lease);return;
   }
   gen=lease->generation;reload=0;
 }
 unsigned pad=0;
 if(*(volatile const uint16_t*)0xc200a7a4u&0x4000u)pad=m==1?NES_LEFT:m==2?NES_A:NES_START;
 if(*(volatile const uint16_t*)0xc200a7ccu&0x4000u)pad|=m==1?NES_RIGHT:m==2?NES_B:NES_SELECT;
 nes_frame(&s->machine,pad,1);
 uint32_t *out=pixels(s);
 for(unsigned i=0;i<NES_W*NES_H;i++){
   const uint8_t *p=NES_RGB[s->machine.fb[i]&63u];
   out[i]=((uint32_t)p[0]<<24)|((uint32_t)p[1]<<16)|((uint32_t)p[2]<<8)|255u;
 }
 shown=1;
 core->lease_release(lease);
}
static void paint(void *ctx){
 (void)ctx;
 if(!mode||!cam->is_photo_liveview())return;
 if(failed){draw->fill_rect(232,120,256,12,0xee4433ff);return;}
 if(!shown||reload||gen!=lease->generation)return;
 Session *s=core->lease_acquire(lease);
 if(!s)return;
 if(gen==lease->generation)draw->draw_image(pixels(s),NES_W,NES_H,232,120);
 core->lease_release(lease);
}
int wl_mod_init(const wl_core_api_t *api){
 core=api;
 cam=wl_get_service(api,WL_SERVICE_CAMERA,1);
 draw=wl_get_service(api,WL_SERVICE_DRAW,1);
 file=wl_get_service(api,WL_SERVICE_FILE,1);
 if(!cam||!draw||!file||!cam->is_photo_liveview||!draw->draw_image||!file->read||!api->lease_free)return 0;
 lease=wl_lease_create(api,sizeof(Session),NULL,NULL);
 if(!lease||!wl_register_menu(api,&page)||!wl_register_tick(api,40,advance,NULL))return 0;
 return wl_register_overlay(api,60,paint,NULL);
}
