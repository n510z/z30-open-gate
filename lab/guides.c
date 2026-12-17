/* Nikon Z30 photo live view. The SDK owns display and menu callbacks. */
#include "wl_sdk.h"
WL_MOD_META(.mod_id="n510z.guides",.version=WL_VER(0,1),.min_core_api=6,
  .required_caps=WL_CORE_FLAG_DRAW|WL_CORE_FLAG_OVERLAY|WL_CORE_FLAG_MENU|WL_CORE_FLAG_SERVICES,
  .name="N510Z Live Guides",.author="n510z");
typedef struct {uint16_t x,y,w,h;} Box;
typedef struct {uint16_t first,count;uint32_t rgba;} Shape;
#include "shapes.inc"
static const wl_camera_ops_t *camera;
static const wl_draw_ops_t *draw;
static volatile uint32_t mode,flip,chart;
static const char *const kinds[]={"Off","Thirds","Golden","Safe 90%","Grid 01","Triangle","Diagonal","Spiral"};
static const char *const corners[]={"Lower R","Lower L","Upper R","Upper L"};
static const char *const charts[]={"Off","RGB ramps","Grey steps"};
static const wl_menu_item_t items[]={
 {WL_MENU_CHOICE,8,1,"Guide",kinds},{WL_MENU_CHOICE,4,2,"Spiral corner",corners},
 {WL_MENU_CHOICE,3,3,"Test pattern",charts},{WL_MENU_ACTION,0,4,"Clear all",NULL}};
static uint32_t get(uint16_t id,void *ctx){
 (void)ctx;return id==1?mode:id==2?flip:id==3?chart:0;
}
static int set(uint16_t id,uint32_t v,void *ctx){
 (void)ctx;
 if(id==1 && v<8)mode=v;
 else if(id==2 && v<4)flip=v;
 else if(id==3 && v<3)chart=v;
 else if(id==4){mode=0;flip=0;chart=0;}
 else return 0;
 return 1;
}
static const wl_menu_page_t page={sizeof(wl_menu_page_t),NULL,4,items,get,set,NULL};
static void paint(void *ctx){
 (void)ctx;
 uint32_t m=mode,f=flip,c=chart;
 if(!(m||c)||!camera->is_photo_liveview())return;
 if(m>=1&&m<=7&&f<=3){
   Shape s=shapes[m==7?6+f:m-1];
   for(unsigned i=s.first;i<s.first+s.count;i++){
    const Box *b=&boxes[i];
    draw->fill_rect(b->x,b->y,b->w,b->h,s.rgba);
   }
 }
 if(c==1 || c==2)for(unsigned i=0;i<16;i++){
   uint32_t x=104+32*i,v=17*i;
   if(c==1)for(unsigned j=0;j<3;j++)draw->fill_rect(x,198+28*j,32,28,(v<<(24-8*j))|255u);
   else draw->fill_rect(x,210,32,60,(v*0x01010100u)|255u);
 }
}
int wl_mod_init(const wl_core_api_t *api){
 camera=wl_get_service(api,WL_SERVICE_CAMERA,1);
 draw=wl_get_service(api,WL_SERVICE_DRAW,1);
 if(!camera||!draw||!camera->is_photo_liveview||!draw->fill_rect)return 0;
 if(!wl_register_menu(api,&page))return 0;
 return wl_register_overlay(api,50,paint,NULL);
}
