/* Z30 C1.20 / WL 2.5 0x6926a9df. Observe four fixed fields only.
 * No driver calls, pointer chasing, register writes, hooks, start/stop or calibration dumps.
 * The two small records go through the SDK config service only in photo live view.
 */
#include "wl_sdk.h"
WL_MOD_META(.mod_id="n510z.ogcheck",.version=WL_VER(1,1),.min_core_api=8,
 .required_caps=WL_CORE_FLAG_MENU|WL_CORE_FLAG_SERVICES|WL_CORE_FLAG_CFG|WL_CORE_FLAG_TICK_BUS,
 .name="OG CHECK",.author="n510z");
#define A_TAG 0x3141474fu /* OGA1 */
#define B_TAG 0x3142474fu /* OGB1 */
#define SLOT(addr) (*(volatile const uint32_t *)(addr))
#define LOAD(x) __atomic_load_n(&(x),__ATOMIC_ACQUIRE)
#define STORE(x,v) __atomic_store_n(&(x),(v),__ATOMIC_RELEASE)
enum { IDLE, WAIT, WATCH, FINISH, SAVED, PARTIAL, ERROR, STOPPED };
static const wl_core_api_t *core;
static const wl_camera_ops_t *cam;
enum { ALL, DRIVE, BANK, BUFFERS };
static uint32_t selected,mode;
static uint32_t state,cmd,drive_ui,bank_ui,count_ui,log_ui;
static unsigned stable,elapsed,run_id,first_ok,seen_drive,seen_bank,flags;
static unsigned samples,nonphoto,handles,first,last,peak,ring_peak;
static unsigned classify(unsigned p,unsigned marker){
 if(!p)return 1;
 if(p==marker)return 2;
 return (p&3u)||p<0x80000000u||p>=0xe0000000u?8:4;
}
static unsigned show(unsigned mask){
 return !mask?0:mask==1?1:mask==2?2:mask==4?3:mask==8?4:5;
}
static void observe(void){
 /* These RAM cells are independent. A zero, unusual or model value never stops sampling. */
 unsigned d=(mode==ALL||mode==DRIVE)?classify(SLOT(0xc18e5000u),0x55000000u):0;
 unsigned b=(mode==ALL||mode==BANK)?classify(SLOT(0xc18e5008u),0x57000000u):0;
 unsigned track=(mode==ALL||mode==BUFFERS);
 unsigned h=track?SLOT(0xc26648d0u):0;
 unsigned n=track?SLOT(0xc1885e74u):0;
 unsigned non=track&&cam->view_kind()!=0;
 seen_drive|=d; seen_bank|=b;
 if(n>254){flags|=1u;n=255;}
 if(!samples)first=n;
 last=n;
 if(n!=255&&n>peak)peak=n;
 if(h){
   handles++;
   if(n!=255&&n>ring_peak)ring_peak=n;
   if(n==40)flags|=2u;
   if(n==60)flags|=4u;
   if(n==30)flags|=8u;
 }
 if(non)nonphoto++;
 samples++;
 STORE(drive_ui,show(seen_drive));STORE(bank_ui,show(seen_bank));
 if(track)STORE(count_ui,((flags&6)==6)?4:(flags&4)?3:(flags&2)?2:(flags&8)?5:handles?6:1);
}
static int save(unsigned tag){
 uint32_t rec[4]={run_id,seen_drive|(seen_bank<<4)|(flags<<8)|(mode<<12)|(samples<<16),
                   first|(last<<8)|(peak<<16)|(ring_peak<<24),nonphoto|(handles<<16)};
 return wl_cfg_write(core,tag,rec)==1;
}
static void step(void *ctx){
 (void)ctx;
 unsigned request=__atomic_exchange_n(&cmd,0,__ATOMIC_ACQ_REL);
 unsigned s=LOAD(state);
 if(request==3){STORE(state,STOPPED);return;}
 if((request&255u)==1&&s==IDLE){
   mode=request>>8;
   s=WAIT; STORE(state,s);
 }else if(request==2&&s==WATCH){
   stable=elapsed=0; s=FINISH; STORE(state,s);
 }
 if(s!=WAIT&&s!=WATCH&&s!=FINISH)return;
 unsigned photo=cam->is_photo_liveview()!=0;
 stable=photo?stable+1:0;elapsed++;
 if(s==WAIT){
   if(elapsed>300){STORE(state,STOPPED);return;}
   if(stable<8)return;
   uint32_t prior[4],final[4];
   unsigned pa=wl_cfg_read(core,A_TAG,prior)?prior[0]:0;
   unsigned pb=wl_cfg_read(core,B_TAG,final)?final[0]:0;
   run_id=(pa>pb?pa:pb)+1u;
   if(!run_id)run_id=1;
   observe();
   first_ok=cam->is_photo_liveview()&&save(A_TAG);
   STORE(log_ui,first_ok?1:2);
   stable=elapsed=0; STORE(state,(mode==DRIVE||mode==BANK)?FINISH:WATCH); return;
 }
 if(samples<1200)observe();
 if(s==WATCH){
   /* Close automatically after observing a ring and return from another view,
      or after 90 s of dispatched ticks. Finish is also available manually. */
   if((handles&&nonphoto&&stable>=16)||elapsed>=360){
      s=FINISH;stable=elapsed=0;STORE(state,s);
   }
   return;
 }
 if(stable>=8&&cam->is_photo_liveview()){
   int second=save(B_TAG);
   STORE(log_ui,second?(first_ok?3:4):(first_ok?5:6));
   STORE(state,second?(first_ok?SAVED:PARTIAL):ERROR);
 }else if(elapsed>=480)STORE(state,STOPPED);
}
static const char *const statuses[]={"Idle","Wait photo","Watching","Finishing","Saved","Partial","SD error","Stopped"};
static const char *const slots[]={"No sample","Zero","Lab value","Other ptr","Unusual","Changed"};
static const char *const counts[]={"No sample","No ring","Saw 40","Saw 60","40 and 60","Saw 30","Other"};
static const char *const logs[]={"No log","First OK","First err","Both OK","Last only","First only","SD error"};
static const char *const modes[]={"All","Drive","Bank 3","Buffers"};
static const wl_menu_item_t items[]={
 {WL_MENU_CHOICE,4,9,"Tests",modes},
 {WL_MENU_ACTION,0,1,"Start test",NULL},{WL_MENU_ACTION,0,2,"Finish and save",NULL},
 {WL_MENU_CHOICE,8,4,"Status",statuses},{WL_MENU_CHOICE,6,5,"Drive slot",slots},
 {WL_MENU_CHOICE,6,6,"Bank 3 slot",slots},{WL_MENU_CHOICE,7,7,"Ring counter",counts},
 {WL_MENU_CHOICE,7,8,"WL.CFG",logs},{WL_MENU_ACTION,0,3,"Cancel",NULL}};
static uint32_t get(uint16_t id,void *ctx){
 (void)ctx;
 switch(id){case 9:return LOAD(selected);case 4:return LOAD(state);case 5:return LOAD(drive_ui);case 6:return LOAD(bank_ui);
 case 7:return LOAD(count_ui);case 8:return LOAD(log_ui);default:return 0;}
}
static int set(uint16_t id,uint32_t value,void *ctx){
 (void)ctx;
 unsigned s=LOAD(state);
 if(id==9){if(s!=IDLE||value>=4||LOAD(cmd))return 0;STORE(selected,value);return 1;}
 if(value||!((id==1&&s==IDLE)||(id==2&&s==WATCH)||(id==3&&(s==WAIT||s==WATCH||s==FINISH))))return 0;
 STORE(cmd,id==1?(1u|(LOAD(selected)<<8)):id);return 1;
}
static const wl_menu_page_t page={sizeof(page),NULL,sizeof(items)/sizeof(items[0]),items,get,set,NULL};
int wl_mod_init(const wl_core_api_t *api){
 if(!api||!api->loader_info||api->loader_info->size<32||api->loader_info->resident_id!=0x6926a9dfu||
    api->loader_info->version_code!=0x0205||!api->cfg_write||!api->cfg_read)return 0;
 core=api;cam=wl_get_service(api,WL_SERVICE_CAMERA,1);
 if(!cam||cam->size<sizeof(*cam)||!cam->view_kind||!cam->is_photo_liveview)return 0;
 return wl_register_menu(api,&page)&&wl_register_tick(api,250,step,NULL);
}
