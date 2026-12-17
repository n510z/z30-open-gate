/* Z30 1.20 only. Read-only input as documented in Wonder Lantern fn_zebra.py.
   No changes to stock Fn routing. All game state lives in this module. */
WL_MOD_META(.mod_id="n510z.snake",.version=WL_VER(0,2),.min_core_api=6,
 .required_caps=WL_CORE_FLAG_DRAW|WL_CORE_FLAG_OVERLAY|WL_CORE_FLAG_MENU|WL_CORE_FLAG_SERVICES,
 .name="N510Z Snake",.author="n510z");
static snake_t game;
static const wl_camera_ops_t *camera;
static const wl_draw_ops_t *draw;
static volatile uint32_t mode,restart;
static uint32_t last,old,queued,ready;
static const char *const speeds[]={"Off","Easy","Normal"};
static const wl_menu_item_t items[]={
 {WL_MENU_CHOICE,3,1,"Snake",speeds},{WL_MENU_ACTION,0,2,"Restart",NULL},
 {WL_MENU_ACTION,0,3,"Stop",NULL}};
static uint32_t get(uint16_t id,void *ctx){(void)ctx;return id==1?mode:0;}
static int set(uint16_t id,uint32_t v,void *ctx){
 (void)ctx;
 if(id==1 && v<3)mode=v;
 else if(id==2){if(!mode)mode=1;}
 else if(id==3)mode=0;
 else return 0;
 restart=1;
 return 1;
}
static const wl_menu_page_t page={sizeof(wl_menu_page_t),NULL,3,items,get,set,NULL};
static void paint(void *ctx){
 (void)ctx;
 if(!mode || !camera->is_photo_liveview()){ready=0;return;}
 uint32_t now=camera->ms();
 uint32_t keys=!!(*(volatile const uint16_t*)0xc200a7a4u&0x4000u)
              |((uint32_t)!!(*(volatile const uint16_t*)0xc200a7ccu&0x4000u)<<1);
 if(restart||!ready){
   if(restart){snake_init(&game,now);restart=0;}
   ready=1;last=now;old=keys;queued=0;
 }
 if(keys!=old&&keys&&(keys==3||!old)){
   static const uint16_t dirs[]={KEY_UP,KEY_RIGHT,KEY_DOWN,KEY_LEFT};
   queued=keys==3?KEY_OK:dirs[(game.dir+(keys==1?3:1))&3];
 }
 old=keys;
 uint32_t dt=mode==1?65:33;
 if(now-last>500)last=now;
 for(int i=0;i<4 && now-last>=dt;i++){
   last+=dt;
   snake_tick(&game,(uint16_t)queued);
   queued=0;
 }
 uint32_t border=game.state==SNAKE_OVER?0xf06144ffu:game.state==SNAKE_PAUSE?0xffc34affu:0x30c4bbffu;
 draw->fill_rect(141,93,438,294,border);
 draw->fill_rect(144,96,432,288,0x0c192affu);
 for(int y=0;y<SNAKE_H;y++)for(int x=0;x<SNAKE_W;x++){
   int c=snake_cell(&game,x,y);
   if(c)draw->fill_rect(145+12*x,373-12*y,10,10,c==3?0xff7239ffu:c==2?0xeaffffffu:0x52eb99ffu);
 }
}
int wl_mod_init(const wl_core_api_t *api){
 camera=wl_get_service(api,WL_SERVICE_CAMERA,1);
 draw=wl_get_service(api,WL_SERVICE_DRAW,1);
 if(!camera||!draw||!camera->ms||!camera->is_photo_liveview||!draw->fill_rect)return 0;
 if(!wl_register_menu(api,&page))return 0;
 return wl_register_overlay(api,55,paint,NULL);
}
