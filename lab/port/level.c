/* SPDX-License-Identifier: GPL-3.0-or-later
 * Photo view version of Z50 sd-menu-wt/level.c. Same four 15-step ramps.
 * UI ownership remains with the camera. */
#include "wl_sdk.h"
WL_MOD_META(.mod_id="n510z.level",.version=WL_VER(0,1),.min_core_api=6,
 .required_caps=WL_CORE_FLAG_DRAW|WL_CORE_FLAG_OVERLAY|WL_CORE_FLAG_MENU|WL_CORE_FLAG_SERVICES,
 .name="N510Z LEVEL",.author="n510z");
static const wl_camera_ops_t *cam;
static const wl_draw_ops_t *d;
static volatile unsigned active;
static const char *const choices[]={"Off","Full","Inset"};
static const wl_menu_item_t items[]={{WL_MENU_CHOICE,3,1,"LEVEL",choices}};
static uint32_t get(uint16_t id,void *ctx){(void)ctx;return id==1?active:0;}
static int set(uint16_t id,uint32_t v,void *ctx){
 (void)ctx;if(id!=1||v>=3)return 0;active=v;return 1;
}
static const wl_menu_page_t page={sizeof(wl_menu_page_t),NULL,1,items,get,set,NULL};
static void paint(void *ctx){
 (void)ctx;unsigned m=active;
 if(!m||!cam->is_photo_liveview())return;
 int w=m==2?32:48, h=m==2?72:120;
 for(unsigned j=0;j<4;j++)for(unsigned i=0;i<15;i++){
   unsigned v=i*255/14;
   unsigned rgb=j?(v<<(32-8*j)):v*0x01010100u;
   d->fill_rect((720-15*w)/2+i*w,(480-4*h)/2+j*h,w,h,rgb|255);
 }
}
int wl_mod_init(const wl_core_api_t *api){
 cam=wl_get_service(api,WL_SERVICE_CAMERA,1);
 d=wl_get_service(api,WL_SERVICE_DRAW,1);
 return cam&&d&&cam->is_photo_liveview&&d->fill_rect&&wl_register_menu(api,&page)&&wl_register_overlay(api,45,paint,NULL);
}
