/* Z30 C1.20 / Wonder Lantern 2.5. Development SDK module for a hosted ARM
 * session. The host supplies the recording lifecycle and capacity reservation.
 * No EEPROM, file, persistent property, PLL or sensor bus writes here. */
#include "wl_sdk.h"
#include "local.inc"
WL_MOD_META(.mod_id="n510z.oglab",.version=WL_VER(0,4),.min_core_api=8,
 .required_caps=WL_CORE_FLAG_MENU|WL_CORE_FLAG_SERVICES,.name="N510Z Open Gate",.author="n510z");
typedef struct {
 uint32_t mode,w,h,num,den,stride,plane,slot,resize_w,resize_h,crop_w,crop_h,pyr1,pyr2;
} Plan;
static const Plan plans[]={
 {0,3840,2160,25000,1000,3984,2176,0xc6cc00,4000,2268,3976,2236,567,284},
 {1,3840,2560,25000,1000,3984,2576,0xeb4400,4000,2688,3976,2640,660,330},
 {2,3216,2160,30000,1001,3984,2176,0xc6cc00,3360,2268,3976,2236,567,284}
};
static volatile unsigned choice=1,session,active,driving,seen,prepared;
static uint16_t t1[188] __attribute__((aligned(4))),t2[74] __attribute__((aligned(4)));
static uint16_t width_height[2] __attribute__((aligned(4)));
static uint16_t raw_a[8],raw_b[8],quarter[10],eighth[10];
static const char *const opts[]={"Stock","3840x2560 25p","3216x2160 30p"};
static const wl_menu_item_t items[]={{WL_MENU_CHOICE,3,1,"Open Gate",opts},
 {WL_MENU_ACTION,0,2,"Apply profile",NULL},{WL_MENU_ACTION,0,3,"Reset to stock",NULL}};
static uint32_t arm_profile(void);
static uint32_t end_session(void);
static uint32_t get(uint16_t id,void *ctx){(void)ctx;return id==1?choice:0;}
static int set(uint16_t id,uint32_t v,void *ctx){
 (void)ctx;
 if(id==2&&v==0)return arm_profile();
 if(id==3&&v==0){end_session();choice=0;return 1;}
 if(id!=1||v>2||session)return 0;prepared=0;choice=v;return 1;
}
static const wl_menu_page_t page={sizeof(wl_menu_page_t),NULL,3,items,get,set,NULL};
static void copybytes(void *dest,const void *from,unsigned n){
 uint8_t *p=dest;const uint8_t *s=from;for(unsigned i=0;i<n;i++)p[i]=s[i];
}
static const Plan *plan(void){return &plans[choice];}
static volatile uint32_t *const crop=(volatile uint32_t*)0xc18dcf40u;
static const uint32_t original[8]={4000,2268,6,8,3976,2236,3976,2236};
static uint32_t reserve(uint32_t num,uint32_t den,uint32_t slot,uint32_t resize_bytes){
 prepared=0;
 if(session||choice>2||!den)return 0;
 const Plan *p=plan();
 if(choice && (p->num!=num||p->den!=den))return 0;
 if(slot<p->slot||resize_bytes<((6000*p->resize_h+511)&~511u))return 0;
 if(choice){
  copybytes(t1,choice==2?t1_30:(const uint8_t*)0x115a6c48,sizeof(t1));
  copybytes(t2,choice==2?t2_30:(const uint8_t*)0x115a7d3c,sizeof(t2));
  t1[0]=3780;t2[11]=3780;t2[54]=p->resize_h;
  if(t1[184]!=p->resize_w||t2[13]!=4000)return 0;
  width_height[0]=p->w;width_height[1]=p->h;
  for(unsigned i=0;i<10;i+=2){
   quarter[i]=1000;quarter[i+1]=p->pyr1;eighth[i]=500;eighth[i+1]=p->pyr2;
  }
 }
 prepared=choice+1;return 1;
}
static uint32_t arm_profile(void){
 if(session||prepared!=choice+1)return 0;
 for(unsigned i=0;i<8;i++)if(crop[i]!=original[i])return 0;
 seen=driving=0;prepared=0;session=1;active=choice;
 if(active==1){crop[1]=2688;crop[5]=2640;crop[7]=2640;}
 return 1;
}
static uint32_t end_session(void){
 unsigned old=seen,m=active;active=driving=0;
 if(m==1){
   if(crop[1]==2688)crop[1]=original[1];
   if(crop[5]==2640)crop[5]=original[5];
   if(crop[7]==2640)crop[7]=original[7];
 }
 prepared=session=0;return old;
}
static void select_row(uint32_t *r,void *ctx){
 (void)ctx;if(!active)return;
 driving=(r[0]==12||r[0]==13);
 if(driving){r[0]+=8;seen|=1;}
}
static void table1(uint32_t *r,void *ctx){
 (void)ctx;if(active&&driving&&r[0]==0x115a6c48u){r[0]=(uint32_t)t1;seen|=2;}
}
static void table2(uint32_t *r,void *ctx){
 (void)ctx;if(active&&driving&&r[0]==0x115a7d3cu){r[0]=(uint32_t)t2;seen|=4;}
}
static void raw(uint32_t *r,void *ctx){
 (void)ctx;if(!active||!driving||!r[1]||!r[2])return;
 const uint16_t *a=(const uint16_t*)r[1],*b=(const uint16_t*)r[2];
 if(a[0]!=56||a[1]!=186||a[2]!=5600||a[3]!=3174||b[1]!=186)return;
 copybytes(raw_a,a,16);copybytes(raw_b,b,16);
 raw_a[1]=190;raw_a[3]=3780;raw_b[1]=190;
 r[1]=(uint32_t)raw_a;r[2]=(uint32_t)raw_b;seen|=8;
}
static void timing(uint32_t *r,void *ctx){
 (void)ctx;
 if(active&&driving&&r[2]==3728&&r[1]&&((const uint32_t*)r[1])[1]==0x00be0038u){r[2]=3780;seen|=16;}
}
static void frame(uint32_t *r,void *ctx){
 (void)ctx;if(!active||!driving)return;
 uint16_t *f=(uint16_t*)r[4];
 if(f[15]!=3984||f[16]!=2176||f[19]!=128)return;
 f[16]=plans[active].plane;f[17]=plans[active].w;f[18]=plans[active].h;seen|=32;
}
static void size(uint32_t *r,void *ctx){
 (void)ctx;if(active&&driving&&r[0]==0x115a4cb0u){r[0]=(uint32_t)width_height;seen|=64;}
}
static void encoder(uint32_t *r,void *ctx){
 (void)ctx;if(active&&driving&&r[2]==3840&&r[3]==2160){
 r[2]=plans[active].w;r[3]=plans[active].h;seen|=128;
 }
}
static void ring(uint32_t *r,void *ctx){
 (void)ctx;if(active&&driving&&r[0]==0xc6cc00){r[0]=plans[active].slot;seen|=256;}
}
static void ring2(uint32_t *r,void *ctx){
 (void)ctx;if(active&&driving&&r[16]==0xc6cc00){r[16]=plans[active].slot;seen|=512;}
}
static void pyramid(uint32_t *r,void *ctx){
 (void)ctx;if(!active||!driving||r[1]>=5)return;
 if(r[2]==0x11571d50){r[2]=(uint32_t)quarter;seen|=1024;}
 else if(r[2]==0x11571dc8){r[2]=(uint32_t)eighth;seen|=2048;}
}
typedef struct {uint32_t ver,bytes;const Plan *(*plan)(void);uint32_t (*start)(uint32_t,uint32_t,uint32_t,uint32_t);uint32_t (*stop)(void);} Ops;
static void resize(uint32_t *r,void *ctx){
 (void)ctx;if(!active||!driving)return;
 uint16_t *f=(uint16_t*)r[4];
 if(f[1]==6000&&f[2]==4000&&f[3]==2268){f[3]=plans[active].resize_h;seen|=4096;}
}
static void resize_slot(uint32_t *r,void *ctx){
 (void)ctx;if(active&&driving&&r[6]==((6000u*2268+511)&~511u)){
   r[6]=(6000*plans[active].resize_h+511)&~511u;seen|=8192;
 }
}
static void pyr_frame(uint32_t *r,void *ctx){
 (void)ctx;if(!active||!driving)return;
 if(r[7]>=0x11571d50&&r[7]<0x11571d64&&r[6]==r[7]+0x78){
   unsigned offset=r[7]-0x11571d50;
   r[7]=(uint32_t)quarter+offset;r[6]=(uint32_t)eighth+offset;seen|=16384;
 }
}
static const Ops ops={1,sizeof(Ops),plan,reserve,end_session};
#define ADD(name,prio) if(!wl_hook_add(api,&h_##name,name,NULL,prio))return 0
int wl_mod_init(const wl_core_api_t *api){
 ADD(select_row,20);
 if(!wl_hook_add(api,&h_row_b,select_row,NULL,WL_HOOK_AFTER|20))return 0;
 if(!wl_hook_add(api,&h_row_c,select_row,NULL,WL_HOOK_AFTER|20))return 0;
 ADD(table1,WL_HOOK_AFTER|20);ADD(table2,WL_HOOK_AFTER|20);
 ADD(raw,20);ADD(timing,20);ADD(frame,20);ADD(size,WL_HOOK_AFTER|20);ADD(encoder,20);
 ADD(ring,20);ADD(ring2,20);ADD(pyramid,20);
 ADD(resize,20);ADD(pyr_frame,20);ADD(resize_slot,WL_HOOK_AFTER|20);
 return wl_service_add(api,"n510z.og",&ops)&&wl_register_menu(api,&page);
}
