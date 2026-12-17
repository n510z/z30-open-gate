/* R23 Z50 S112 input, offline WL ARM lab. No persistent properties or flash. Sensor translation for a virtual drive image only. */
#include "wl_sdk.h"
#include "local.inc"
WL_MOD_META(.mod_id="n510z.oglab",.version=WL_VER(0,23),.min_core_api=8,
 .required_caps=WL_CORE_FLAG_MENU|WL_CORE_FLAG_SERVICES,.name="N510Z Open Gate",.author="n510z");
typedef struct {
 uint32_t mode,w,h,num,den,stride,plane,slot,resize_w,resize_h,crop_w,crop_h,pyr1,pyr2;
} Plan;
static const Plan plans[]={
 {0,3840,2160,25000,1000,3984,2176,0xc6cc00,4000,2268,3976,2236,567,284},
 {1,3840,2560,25000,1000,3984,2576,0xeb4400,4000,2688,3976,2640,660,330},
 {2,3216,2160,30000,1001,3984,2176,0xc6cc00,3360,2268,3976,2236,567,284}
};
static volatile unsigned choice,applied,session,active,driving,seen,live,matched,primed,clip,spi_lines,spi_start,opens,closes;
static unsigned file_count(void){
 uint32_t a=*(volatile uint32_t*)0xc1810ee4u;
 if(a<0xc0000000u||a>=0xd0000000u||(a&3))return 0;
 uint32_t n=*(volatile uint32_t*)a;
 return n<=10?n:0;
}
static uint16_t t1[188] __attribute__((aligned(4))),t2[74] __attribute__((aligned(4)));
static uint16_t width_height[2] __attribute__((aligned(4)));
static uint16_t raw_a[8],raw_b[8],quarter[10],eighth[10];
static const char *const opts[]={"Stock","3840x2560 25p","3216x2160 30p"};
static const wl_menu_item_t items[]={{WL_MENU_CHOICE,3,1,"Open Gate",opts},
 {WL_MENU_ACTION,0,2,"Apply profile",NULL},{WL_MENU_ACTION,0,3,"Reset to stock",NULL}};
static volatile unsigned rs_owned;
static volatile unsigned pending,stages,failure,translated,restore_due,busy;
static volatile unsigned returning;
static int switch_rawrs(unsigned recording);
static int restore_preview(void);
static uint32_t arm_profile(void);
static uint32_t end_session(void);
static uint32_t get(uint16_t id,void *ctx){(void)ctx;return id==1?choice:0;}
static int set(uint16_t id,uint32_t v,void *ctx){
 (void)ctx;
 /* Never change the source profile while the sensor task still owns it. */
 if(busy||pending||(restore_due&&id!=3))return 0;
 if(id==2&&v==0){
   if(!arm_profile())return 0;
   applied=choice;return 1;
 }
 if(id==3&&v==0&&!live&&!clip&&!file_count()){applied=0;end_session();if(!restore_preview()||rs_owned)return 0;choice=0;return 1;}
 if(id!=1||v>2||session||rs_owned||live||clip||file_count())return 0;
 applied=0;choice=v;return 1;
}
static const wl_menu_page_t page={sizeof(wl_menu_page_t),NULL,3,items,get,set,NULL};
static void copybytes(void *dest,const void *from,unsigned n){
 uint8_t *p=dest;const uint8_t *s=from;for(unsigned i=0;i<n;i++)p[i]=s[i];
}
static const Plan *plan(void){return &plans[choice];}
static volatile uint32_t *const crop=(volatile uint32_t*)0xc18dcf40u;
static const uint32_t original[8]={4000,2268,6,8,3976,2236,3976,2236};
/* Mode 5 only. Shadow the SDK's current registration list in mod RAM.
 * The stock ROM and all common pools stay intact. */
#define RING_HANDLE (*(volatile uint32_t*)0xc26648d0u)
#define BASES ((volatile uint32_t*)0xc2664734u)
#define BANK5 ((const uint32_t*)0x11572fc4u)
#define BANK27 0xafa64000u
static uint32_t shadow[80];
static const uint32_t imp[]={104,0x2d9c000,0x16ce000,0,BANK27,0x700};
static const uint32_t yuv[]={104,0x25464000,0x18d9800,24,0x8a600000,0x701};
static const uint32_t old27[]={104,0x220b000,0x1105800,0,0xf236ac00,0x700};
static const uint32_t old44[]={104,0x2e97d000,0x18d9800,30,0x8a600000,0x701};
static int check_bank(void){
 if(BANK5[27]!=0x11572f94||BANK5[44]!=0x115737dc)return 0;
 for(unsigned i=0;i<6;i++){
  if(((const uint32_t*)BANK5[27])[i]!=old27[i]||((const uint32_t*)BANK5[44])[i]!=old44[i])return 0;
 }
 return yuv[4]+yuv[1]==imp[4]&&imp[4]+imp[1]<=old44[4]+old44[1];
}
#define VIRTUAL_DRIVE 0x55000000u
static int virtual_only(void){return *(volatile uint32_t*)0xc18e5000u==VIRTUAL_DRIVE;}
static void layout(uint32_t *r,void *ctx){
 (void)ctx;
 unsigned i=r[1];
 if(!virtual_only()||(i!=27&&i!=44)||r[0]!=BANK5[i]||!check_bank())return;
 r[0]=shadow[i];BASES[i]=((const uint32_t*)r[0])[4];
}
static int installed(void){
 return virtual_only()&&*(volatile uint8_t*)0xc2664874u==5&&BASES[27]==imp[4]&&BASES[44]==yuv[4];
}
/* Mirror the C1.20 in-place transition producer at 0x101fc85e.
 * The descriptor itself is the current live-view request used by 0x101fba44.
 * Take a private snapshot so that changes to the producer cannot leak into an
 * already queued request, and restore exactly the profile we entered from. */
#define PREVIEW ((const volatile uint8_t*)0xc239b4c0u)
#define SENSOR ((const volatile uint8_t*)0xc18e4ebcu)
static uint32_t saved_preview[37];
static int valid_window(void){
 if(!virtual_only())return 0;
 const volatile uint8_t *q=(const volatile uint8_t*)(VIRTUAL_DRIVE+0xe24c0u);
 return *(const volatile uint16_t*)(VIRTUAL_DRIVE+0xe36c0u)==24&&
   q[0]==0x81&&!q[1]&&!q[2]&&q[3]==0x0c&&q[4]==0x21&&
   q[13]==0x34&&q[14]==1&&q[15]==0x66&&q[16]==0x0c;
}
/* Accept only the mapper, intermediate and final call sites for the
 * requested route. Do not complete a cold start on a live switch result. */
static void sensor_result(uint32_t *r,void *ctx){
 (void)ctx;
 if(!pending)return;
 unsigned lr=r[13];
 if(pending==2){
   if(lr==0x100f10f9u)stages|=1;
   else if(lr==0x100efb43u)stages|=2;
   else if(lr==0x100effc9u)stages|=4;
   else return;
   failure|=r[0];
   if(lr==0x100effc9u)pending=0;
   return;
 }
 if(lr==0x100f177fu)stages|=1;
 else if(lr==0x100f00c3u)stages|=2;
 else if(lr==0x100f0103u)stages|=4;
 else return;
 failure|=r[0];
 if(lr==0x100f0103u)pending=0;
}
/* C1.20 event 1 owns initial power-up. Ask the native producer to start
 * stock preview first, without setting the sensor-ready flag ourselves.
 * A failed cold start can still leave the native flag set. Latch the error
 * until a fresh boot rather than trusting a subsequent hot request. */
#define PREVIEW_READY (*(volatile uint32_t*)0xc18a632cu)
static volatile unsigned boot_fault;
/* 1007529c writes rate to descriptor+29. Offset 27 comes from
 * 10072dce (0 or 3), not from the rate byte. Support only the
 * validated virtual path with area selector 0 and no extra options. */
static int movie_preview(const volatile uint8_t *p){
 return p[0x24]==5&&p[0x25]==2&&!p[0x26]&&!p[0x27]&&!p[0x28]&&
        (p[0x29]==4||p[0x29]==5);
}
/* Bench contract only. The source is the synthetic drive, and the
 * registers below belong to the virtual capture block. A matching
 * register readback says nothing about a sensor's actual output. */
static int geometry_input(void){
 if(!virtual_only()||*(volatile uint32_t*)0xc18e4ff8u!=0x100b0fcfu)return 0;
 const volatile uint16_t *raw=(const volatile uint16_t*)(VIRTUAL_DRIVE+0x5340u);
 if(raw[0]!=56||raw[1]!=186||raw[2]!=5600||raw[3]!=3174||raw[6]!=186)return 0;
 for(unsigned i=0;i<4;i++){
   unsigned row=i<2?12+i:18+i;
   const volatile uint16_t *p=(const volatile uint16_t*)(VIRTUAL_DRIVE+0x8e0u+80u*row);
   /* S112 has alternating inactive and image records. Retain all guard checks
    * for the active rows. Refuse any other inactive geometry or pairing. */
   if(!(row&1u)){
      if(p[0]!=5656||p[1]!=12||p[2]||p[3]||p[4]!=2||p[5]!=256)return 0;
      continue;
   }
   if(p[0]!=5656||p[1]!=5600||p[2]!=56||
      p[3]!=(i<2?186:190)||p[4]!=(i<2?3174:3728))return 0;
 }
 return 1;
}
static volatile unsigned tg_hits,raw_hits;
static int geometry_output(unsigned target){
 if(!virtual_only()||tg_hits!=2||raw_hits!=1)return 0;
 unsigned h=target?3780:3174,y=target?190:186;
 return *(volatile uint32_t*)0x2006123cu==h&&
        *(volatile uint32_t*)0x20068508u==((y<<16)|56u)&&
        *(volatile uint32_t*)0x2006850cu==((h<<16)|5600u)&&
        (*(volatile uint32_t*)0x20068814u&65535u)==y;
}
static int start_preview(void){
 if(busy||pending||active||boot_fault||!installed()||!valid_window())return 0;
 if(PREVIEW_READY)return 1;
 if(PREVIEW[0]!=0||!movie_preview(PREVIEW)||*(volatile uint32_t*)0xc18a6390u)return 0;
 /* Same high byte as the version check in 0x1013fe06. */
 if(*(volatile uint8_t*)(VIRTUAL_DRIVE+0xe0014u)!=0x10)return 0;
 unsigned rate=PREVIEW[0x29];
 busy=1;
 stages=failure=translated=0;
 tg_hits=raw_hits=0;
 pending=2;
 ((void(*)(void))0x101fba45u)();
 for(unsigned i=0;pending&&i<100;i++)
    ((void(*)(uint32_t))0x1021994bu)(2);
 int ok=!pending&&!failure&&stages==7&&PREVIEW_READY==1&&translated==1&&
    SENSOR[0]==6&&SENSOR[0x5f]==rate&&*(volatile uint8_t*)0xc239bbe4u==rate&&
    *(volatile uint16_t*)0xc18e4f64u!=0;
 ok=ok&&geometry_output(0);
 if(!ok)boot_fault=1;
 busy=0;
 return ok;
}
/* A late response to a timed-out STOP can complete the saved transition.
 * Require the same three native replies and the exact stock window as on
 * the synchronous path. Never accept a late start response as a restore. */
static int back_in_preview(void){
 unsigned rate=((uint8_t*)saved_preview)[0x29];
 return returning&&!pending&&!failure&&geometry_output(0)&&stages==7&&translated==1&&
        SENSOR[0]==6&&SENSOR[0x5f]==rate&&*(volatile uint8_t*)0xc239bbe4u==rate;
}
static int transition(unsigned target){
 if(busy||pending||!installed()||!valid_window())return 0;
 busy=1;
 uint32_t req[3]={(uint32_t)saved_preview,saved_preview[11],0},out[2]={0,0};
 unsigned rate=target?(target==1?5:4):((uint8_t*)saved_preview)[0x29];
 stages=failure=translated=0;
 tg_hits=raw_hits=0;
 returning=!target;
 pending=1;
 ((void(*)(uint32_t*,uint32_t*))0x100f15a3u)(req,out);
 for(unsigned i=0;pending&&i<100;i++)
     ((void(*)(uint32_t))0x1021994bu)(2);
 int ok=!pending&&!failure&&stages==7&&SENSOR[0]==6&&SENSOR[0x5f]==rate&&
    *(volatile uint8_t*)0xc239bbe4u==rate&&translated==(target?2u:1u);
 ok=ok&&geometry_output(target);
 if(target)ok=ok&&driving&&(seen&1)&&*(volatile uint32_t*)0xc18e4f5cu>=3780;
 busy=0;
 return ok;
}
static int enter_preview(void){
 if(pending||busy||restore_due)return 0;
 /* Bare codec requests without an allocated movie controller use the
  * late native sensor message, not the UI preview bootstrap. */
 if(!PREVIEW_READY)return 1;
 if(!geometry_input()||!valid_window()||SENSOR[0]!=6||!movie_preview(PREVIEW)||
    (PREVIEW[0]!=0&&PREVIEW[0]!=2)||
    PREVIEW[0x29]!=SENSOR[0x5f]||*(volatile uint32_t*)0xc18a6390u)return 0;
 /* Conservative bench bound only. This does not certify a physical sensor. */
 unsigned line=*(volatile uint16_t*)0xc18e4f64u;
 if(!line||line*3780u>(active==1?2880000u:2402400u))return 0;
 for(unsigned i=0;i<sizeof(saved_preview);i++)((uint8_t*)saved_preview)[i]=PREVIEW[i];
 restore_due=1;
 return transition(active);
}
static int restore_preview(void){
 if(!restore_due)return 1;
 if(busy||pending||active||!installed()||!valid_window())return 0;
 if(!back_in_preview()&&!transition(0))return 0;
 returning=0;
 restore_due=0;
 return 1;
}
static void imp_size(uint32_t *r,void *ctx){
 (void)ctx;
 if(installed()&&r[0]==BANK5[27])r[0]=(uint32_t)imp;
}
static uint32_t prepare(void){
 if(rs_owned||session||choice>2||live||clip||file_count()||RING_HANDLE)return 0;
 const Plan *p=plan();
 if(choice&&(!installed()||!check_bank()||p->slot>yuv[1]/40||
     ((6000*p->resize_h+511)&~511u)>0x11a8000u))return 0;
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
 return 1;
}
static uint32_t arm_profile(void){
 if(busy||pending||restore_due||!prepare())return 0;
 for(unsigned i=0;i<8;i++)if(crop[i]!=original[i])return 0;
 spi_lines=spi_start=seen=driving=matched=primed=0;session=1;active=0;return 1;
}
/* Firmware copies its 120-byte request into CTRL, then fans it out to
 * the MOV recorder and the encoder. Change the controller's RAM copy once. */
#define CTRL 0xc1f68ed8u
#define ENC_TASK 0xc1f68cc8u
#define REC_TASK 0xc1f69750u
static volatile uint8_t saved_code,changed;
static void match(uint32_t *r,void *ctx){
 (void)ctx;if(!session||live||!choice||!r[0])return;
 const uint8_t *mode=(const uint8_t*)r[0]+0x6e;
 if(mode[0]||mode[1]!=(choice==1?3:2)||mode[2]>1||!installed()){end_session();return;}
 if(active)return;
 for(unsigned i=0;i<8;i++)if(crop[i]!=original[i]){end_session();return;}
 matched=1;active=choice;
 if(active==1){crop[1]=2688;crop[5]=2640;crop[7]=2640;}
}
static void apply_request(void *ctx){
 if(!applied||applied!=choice||live||clip||file_count()||RING_HANDLE)return;
 if(!session&&!arm_profile())return;
 volatile uint8_t *m=(volatile uint8_t*)(CTRL+0x6eu);
 if(!installed()||m[0]||m[1]<2||m[1]>3||m[2]>1||m[4]==1){end_session();return;}
 for(unsigned i=0;i<8;i++)if(crop[i]!=original[i]){end_session();return;}
 saved_code=m[1];changed=1;
 m[1]=choice==1?3:2;
 uint32_t loc=CTRL;match(&loc,ctx);
 if(active&&!enter_preview())end_session();
}
/* Only own handles obtained from empty slots by this transaction.
 * Mirror 0x1009b100 (two IMP surfaces, movie ring) and the teardown
 * order at 0x1009abb6/0x1009ac06. A reused handle is never ours. */
#define IMP_HANDLE (*(volatile uint32_t*)0xc26648b4u)
static volatile uint32_t owned_imp,owned_ring;
/* Virtual RAWRS output. A separate four-slot pool (17) is the input
 * to the next stage, not the encoded YUV movie ring. The C1.20 boot
 * routine at 100b152c initializes the two-consumer queue before REC. */
#define RESIZE_QUEUE ((volatile uint32_t*)0xc2663794u)
#define RESIZE_BANK ((volatile uint32_t*)0xc1dbe810u)
#define RESIZE_HANDLE (*(volatile uint32_t*)0xc266488cu)
#define DMA_ENABLE (*(volatile uint32_t*)0x2006952cu)
#define FRAME_BASE 0x82600000u
#define FRAME_SPAN 0x11a8000u
static volatile unsigned dma_owned,dma_started,dma_retry;
static int queue_ready(void){
 if(!virtual_only()||RESIZE_QUEUE[0]!=2)return 0;
 for(unsigned i=0;i<6;i++){
   volatile uint32_t *q=RESIZE_QUEUE+6+8*i;
   if(q[2]||q[3]!=24||!q[4])return 0;
 }
 return 1;
}
/* C1.20 movie YUV queue. The virtual boot task initializes its four
 * lists at 10098756. Never reset a live queue or someone else's ring. */
#define MOVQ ((volatile uint32_t*)0xc2346624u)
#define NBUILT (*(volatile uint32_t*)0xc1885e74u)
static volatile unsigned yuv_owner,owned_stride;
static int yuv_lists(unsigned count){
 if(!virtual_only()||MOVQ[0]||MOVQ[4]||MOVQ[5]||NBUILT!=count)return 0;
 for(unsigned i=0;i<4;i++){
  volatile uint32_t *p=MOVQ+6+i*8;
  if(p[2]!=(i?0:count)||p[3]!=240||!p[4])return 0;
 }
 return 1;
}
static int yuv_idle(void){return !yuv_owner&&yuv_lists(0);}
static int yuv_make(uint32_t *job){
 if(!yuv_idle()||!owned_ring||RING_HANDLE!=owned_ring||!job[0x144/4])return 0;
 /* Same 30 initial objects as 1009b1a4. 10098d2c supplies the last ten. */
 if(active!=1&&active!=2)return 0;
 owned_stride=plans[active].slot;
 yuv_owner=owned_ring;
 ((void(*)(void*,unsigned))0x10098c93u)(job,30);
 return yuv_lists(30);
}
static volatile unsigned parked;
static int yuv_drop(void){
 if(!yuv_owner)return 1;
 if(!virtual_only()||yuv_owner!=owned_ring||RING_HANDLE!=owned_ring||NBUILT>40)return 0;
 /* The preview task checks only the held list. A foreign owner may
  * release its last hold via 1009b42c before our final completion. Keep
  * an independent hold, using only slots acquired through the ROM API. */
 unsigned count=NBUILT,held=MOVQ[16];
 if(MOVQ[24]||MOVQ[32]||held>(parked?1u:0u)){
    if(!parked&&count>=30&&held<count&&MOVQ[8]==count-held&&owned_stride){
       for(unsigned i=0;i<count;i++){
          unsigned address=yuv[4]+i*owned_stride;
          if(((unsigned(*)(unsigned,unsigned,volatile void*,unsigned))0x100f517bu)
              (address,4,MOVQ,0)){
             parked=address;
             break;
          }
       }
    }
    if(!parked)boot_fault=1;
    return 0;
 }
 if(parked){
    if(held!=1||MOVQ[8]+1!=count||
       !((unsigned(*)(unsigned,volatile void*))0x100f52f1u)(parked,MOVQ))return 0;
    parked=0;
 }
 if(!yuv_lists(NBUILT))return 0;
 /* Split 1009b21c before its tail branch. Only drop_buffers may return
  * the backing ring to pool 44. No pending consumer may keep a pointer. */
 ((void(*)(volatile void*))0x100f4fa9u)(MOVQ);
 NBUILT=0;
 if(!yuv_lists(0))return 0;
 owned_stride=0;
 yuv_owner=0;
 return 1;
}
static int dma_available(void){
 if(!queue_ready()||dma_owned||dma_started||RESIZE_HANDLE||
    BASES[17]!=FRAME_BASE||RESIZE_BANK[0]!=FRAME_BASE||
    RESIZE_BANK[1]!=4*FRAME_SPAN||RESIZE_BANK[2]!=FRAME_SPAN||
    RESIZE_BANK[4]!=4||RESIZE_BANK[0x2f6c/4]||BASES[78]||
    *(volatile uint32_t*)0xc18c7560u||(DMA_ENABLE&3)||
    *(volatile uint32_t*)0xc26636b0u||*(volatile uint8_t*)0xc26636bcu)return 0;
 return ((unsigned(*)(unsigned))0x100cc6f7u)(17)==1;
}
static volatile unsigned native_teardown;
static void dma_disable(void){
   ((void(*)(unsigned))0x100cb755u)(2);
   ((void(*)(unsigned))0x100cb7f9u)(0);
   ((void(*)(unsigned))0x100cb803u)(0);
   ((void(*)(unsigned))0x100cb513u)(0x180);
   if(DMA_ENABLE&3)boot_fault=1;
   dma_started=0;
}
static int dma_owner(void){
 return virtual_only()&&dma_owned&&RESIZE_HANDLE==dma_owned&&RESIZE_BANK[0x2f6c/4]&&
        !*(volatile uint32_t*)0xc26636b0u&&!*(volatile uint8_t*)0xc26636bcu;
}
/* The native STOP at 10076298 retires these four slots while MOVFS can
 * still be writing. Never call 100b3728 a second time on this path.
 * The virtual device has synchronous disarm. A missed completion latches
 * a fault for this boot, it cannot certify a physical DMA fence. */
static void quiesce(uint32_t *r,void *ctx){
 (void)ctx;
 if(!dma_owned||!virtual_only())return;
 if(!dma_owner()||r[13]!=0x10074c91u){boot_fault=1;return;}
 if(dma_started){
   if(!((unsigned(*)(unsigned,unsigned))0x100b0369u)(0x300,1))boot_fault=1;
   if(!dma_owner()){boot_fault=1;return;}
   dma_disable();
 }
 native_teardown=1;
}
static int dma_release(void){
 if(!dma_owned)return !dma_started;
 if(!virtual_only())return 0;
 if(!native_teardown){
   /* The open failed before the ordinary STOP path ran. */
   if(!dma_owner())return 0;
   if(dma_started){
     if(!((unsigned(*)(unsigned,unsigned))0x100b0369u)(0x300,1)||!dma_owner())return 0;
     dma_disable();
   }
   if(!((unsigned(*)(void))0x100b3729u)())return 0;
 }
 if(RESIZE_HANDLE||RESIZE_BANK[0x2f6c/4]||!queue_ready()||(DMA_ENABLE&3))return 0;
 native_teardown=dma_owned=0;
 return 1;
}
static int dma_begin(uint32_t *job,uint32_t *info){
 if(!dma_available()||!active||!driving||!live||info[0] !=1||info[1]||
    ((uint8_t*)info)[0x2555]||((uint8_t*)info)[0x144a]!=8)return 0;
 /* Split 100b35b2 before the first use of the ring descriptor.
  * Do not fall through into 100f3cd8 on allocation failure. */
 if(!((unsigned(*)(void*,unsigned))0x10143f6fu)(info,4)||!RESIZE_HANDLE)return 0;
 dma_owned=RESIZE_HANDLE;
 uint32_t *desc=((uint32_t*(*)(unsigned,unsigned))0x101440abu)(0,0);
 if(!desc||desc[0]!=FRAME_BASE||desc[1]!=4*FRAME_SPAN||desc[2]!=FRAME_SPAN||desc[3]!=4)return 0;
 ((void(*)(void*,void*,volatile void*))0x100f3cd9u)(desc,info,RESIZE_QUEUE);
 if(RESIZE_QUEUE[8]!=4)return 0;
 uint32_t *frame=((uint32_t*(*)(unsigned,volatile void*))0x100f53efu)(0,RESIZE_QUEUE);
 if(!frame||frame[3]!=FRAME_BASE||frame[13]!=FRAME_BASE)return 0;
 const uint16_t *p=(const uint16_t*)(frame+9);
 unsigned h=plans[active].resize_h;
 if(p[0]!=2||p[1]!=6000||p[2]!=4000||p[3]!=h||p[4]!=4000||p[5]!=h||6000*h>FRAME_SPAN)return 0;
 uint32_t clients[8],a[4],b[8];
 for(unsigned i=0;i<8;i++)((volatile uint32_t*)clients)[i]=0;
 for(unsigned i=0;i<4;i++)((volatile uint32_t*)a)[i]=0;
 for(unsigned i=0;i<8;i++)((volatile uint32_t*)b)[i]=0;
 clients[6]=(uint32_t)a;clients[7]=(uint32_t)b;
 job[0x68/4]=(uint32_t)frame;
 ((void(*)(void*,unsigned,void*))0x10074ce7u)(job,0,clients);
 job[0x68/4]=0;
 if(a[3]!=(uint32_t)frame||b[6]!=a[3]||b[0]!=8||a[2]||b[4])return 0;
 /* The two operations dispatched by 100b29b8 and 100b29ca. Leave
  * the shared ISP ownership mask and unrelated clients untouched. */
 dma_started=1;
 if(!((unsigned(*)(void*,unsigned))0x100b4333u)(a,0)||
    !((unsigned(*)(void*,unsigned))0x100b42cbu)(b,0))return 0;
 if((DMA_ENABLE&3)!=3)return 0;
 for(unsigned i=0;i<2;i++){
   const volatile uint32_t *out=(const volatile uint32_t*)(0x20069504u+20*i);
   const volatile uint32_t *dma=(const volatile uint32_t*)(0x20069800u+512*i);
   if(out[0]!=(4000u<<16)||out[1]!=(h<<16)||dma[2]!=6000)return 0;
   for(unsigned j=0;j<4;j++)if(dma[20+j]!=FRAME_BASE+FRAME_SPAN*j)return 0;
 }
 return 1;
}
static int drop_buffers(void){
 if(!virtual_only()||clip||file_count())return 0;
 if((owned_imp&&IMP_HANDLE!=owned_imp)||(owned_ring&&RING_HANDLE!=owned_ring))return 0;
 if(!dma_release()||!yuv_drop()){dma_retry=1;return 0;}
 dma_retry=0;
 if(owned_imp){
  unsigned ok=((unsigned(*)(void))0x10145bafu)();
  if(!IMP_HANDLE)owned_imp=0;
  if(!ok||owned_imp)return 0;
 }
 if(owned_ring){
  unsigned ok=((unsigned(*)(void))0x101469e9u)();
  if(!RING_HANDLE)owned_ring=0;
  if(!ok||owned_ring)return 0;
 }
 return 1;
}
/* 100f694c resolves its own T2 record instead of calling the getter.
 * The original index/count checks have completed and r1 holds the base of the only movie record, r0 the scaled variant index.
 * Redirect ONLY the movie size lookup. Code 4 retains its 1400x794 output. */
static void output_info(uint32_t *r,void *ctx){
 (void)ctx;
 if(active==1&&driving&&installed()&&r[5]==8&&!r[0]&&r[1]==0x115a7d3cu)
    r[1]=(uint32_t)t2;
}
/* Virtual movie controller. Keep Nikon's settings separate from the sensor
 * message, and build only the RAWRS part of the multi-client request.
 * Mirror the stores at 1015e1f8 and the controller at 100751b4. */
#define RS_CACHE (*(volatile uint8_t*)0xc18c74b0u)
static uint32_t rs_info[0x2ce4/4],rs_job[0x274/4];
static int switch_rawrs(unsigned recording){
 if(!installed()||!virtual_only())return 0;
 unsigned code=recording?8u:4u;
 if(recording){
   if(!active||!driving||!live||(RS_CACHE!=4&&RS_CACHE!=0))return 0;
 }else if(active||RS_CACHE!=8)return 0;
 uint8_t *info=(uint8_t*)rs_info;
 const uint8_t *preview=(const uint8_t*)saved_preview;
 if(!movie_preview(preview))return 0;
 rs_info[0]=1; /* movie */
 rs_info[1]=recording?0u:1u;
 info[0x4d4]=0;
 info[0x4d5]=preview[0x25];
 info[0x4d6]=recording?(active==1?5:4):preview[0x29];
 if(info[0x4d6]!=SENSOR[0x5f])return 0;
 rs_job[0x144/4]=(uint32_t)rs_info;
 unsigned selected=((unsigned(*)(void*))0x100f6d55u)(info);
 if(selected!=code)return 0;
 info[0x144a]=selected;
 typedef unsigned (*getter_t)(unsigned,unsigned,void*);
 if(!((getter_t)0x100f694du)(selected,0,info+0x2ce0)||
    !((getter_t)0x100f6ce1u)(selected,0,info+0x2cdc))return 0;
 unsigned dims=recording?(4000u|(plans[active].resize_h<<16)):(1400u|(794u<<16));
 if(rs_info[0x2ce0/4]!=dims)return 0;
 uint32_t args[5],clients[8];
 for(unsigned i=0;i<5;i++)((volatile uint32_t*)args)[i]=0;
 for(unsigned i=1;i<8;i++)((volatile uint32_t*)clients)[i]=0;
 clients[0]=(uint32_t)args;
 ((void(*)(void*,unsigned,void*))0x10074ce7u)(rs_job,0,clients);
 if((args[0]&65535u)!=selected)return 0;
 /* Split 100b2cc0 into its wait and dispatch. A timeout cannot be
  * treated as permission to touch the hardware shadow registers. */
 if(!((unsigned(*)(unsigned,unsigned))0x100b0369u)(2,1))return 0;
 if(recording?(RS_CACHE!=0&&RS_CACHE!=4):RS_CACHE!=8)return 0;
 unsigned ok=((unsigned(*)(unsigned,void*))0x100b2b8fu)(2,clients);
 if(recording&&RS_CACHE==8)rs_owned=1;
 if(!ok||RS_CACHE!=selected)return 0;
 rs_owned=recording;
 return 1;
}
static int take_buffers(void){
 if(!installed()||!active||!driving||owned_imp||owned_ring||IMP_HANDLE||RING_HANDLE||
    *(volatile uint32_t*)0xc18c755cu)return 0;
 const uint8_t *desc=(const uint8_t*)saved_preview;
 if(!((unsigned(*)(const void*,unsigned))0x10145b3bu)(desc,2)||!IMP_HANDLE)return 0;
 owned_imp=IMP_HANDLE;
 if(!((unsigned(*)(const void*,unsigned))0x1014696fu)(desc+0x25,60)||!RING_HANDLE){
    drop_buffers();return 0;
 }
 owned_ring=RING_HANDLE;
 if(!live||!switch_rawrs(1)||!dma_begin(rs_job,rs_info)||!yuv_make(rs_job)){drop_buffers();return 0;}
 return 1;
}
/* The UI reads file statistics even on an early refusal. With index zero
 * 102cb2d6/102cb31e can latch 1/1 in an otherwise idle MOVFS context.
 * Remember only an initially clean, inactive, fixed C1.20 task. */
static volatile unsigned empty_refusal;
static int no_file_task(void){
 if(!virtual_only()||*(volatile uint32_t*)0xc1810ee4u!=0xc1f4a178u||
    *(volatile uint32_t*)0xc1810ef0u||*(volatile uint8_t*)0xc18110dcu||
    *(volatile uint8_t*)0xc18110c0u||*(volatile uint8_t*)0xc18110d0u||
    clip||live||*(volatile uint32_t*)0xc1f69868u||
    *(volatile uint16_t*)0xc1f6986cu)return 0;
 const volatile uint32_t *s=(const volatile uint32_t*)0xc1f4a178u;
 if(s[0]||s[1]||s[5]||s[2]>10)return 0;
 for(unsigned i=0x50/4;i<=0x64/4;i++)if(s[i])return 0;
 return 1;
}
/* Only retry after both native handles are retired. A preview request
 * from another client invalidates the saved configuration. In this case
 * do not replay its old settings automatically on the next REC. */
static void recover_stop(void){
 if((!rs_owned&&!restore_due)||active||session||pending||busy||live||clip||
    owned_imp||owned_ring||IMP_HANDLE||RING_HANDLE||file_count()||boot_fault||
    !installed()||PREVIEW_READY!=1||SENSOR[0]!=6||
    *(volatile uint32_t*)0xc18a6390u||*(volatile uint32_t*)0xc18c755cu)return;
 const uint8_t *saved=(const uint8_t*)saved_preview;
 for(unsigned i=0;i<sizeof(saved_preview);i++)if(saved[i]!=PREVIEW[i])return;
 if(restore_preview()&&rs_owned)switch_rawrs(0);
}
/* C1.20 registers a listener before posting UI START. After that point
 * the upper layer can acknowledge acceptance even on a refused recording.
 * Guard the START entry at 10230ccc before it reaches 10230cf0. Use Nikon's
 * native null-listener refusal path. Never interfere with STOP (0x28).
 * The later admission check still protects other clients. */
static void preflight(uint32_t *r,void *ctx){
 (void)ctx;
 if(!r[1]||!virtual_only()||*(volatile uint8_t*)0xc23a4f28u!=2)return;
 if(boot_fault||busy||pending){r[1]=0;return;}
 if(dma_retry&&(!drop_buffers()||busy||pending||boot_fault)){r[1]=0;return;}
 if(active||live||clip||file_count())return;
 if(applied&&applied==choice&&(!geometry_input()||!dma_available()||!yuv_idle())){r[1]=0;return;}
 if(session||(!restore_due&&!rs_owned))return;
 if(*(volatile uint32_t*)0xc23a55a0u)return;
 recover_stop();
 if(restore_due||rs_owned||pending||busy)r[1]=0;
}
static void retire(uint32_t *r,void *ctx){
 (void)ctx;
 if(r[13]!=0x10285c2bu)return;
 if(owned_imp||owned_ring){
    /* One bounded retry for a failed synchronous sensor transfer on STOP.
     * No additional wait for a task still in flight or an ISP-only timeout. */
    if(drop_buffers()&&restore_due&&returning&&failure)recover_stop();
 }
 if(empty_refusal){
   empty_refusal=0;
   const volatile uint32_t *s=(const volatile uint32_t*)0xc1f4a178u;
   if(no_file_task()&&s[3]==1&&s[4]==1)
     ((void(*)(void))0x102ca11fu)();
 }
}
/* After the controller prologue r5 is the native request failure flag.
 * For a running preview, finish the switch before either worker gets a copy.
 * Respect native admission checks. Do not switch on an ambiguous limit mode. */
static void admit_request(uint32_t *r,void *ctx){
 if(!virtual_only())return;
 /* A STOP wait may have expired after the file and sensor were restored.
  * Retry only our own pending transition before accepting another request. */
 if(rs_owned||restore_due)recover_stop();
 if(rs_owned||pending||busy||restore_due||owned_imp||owned_ring||boot_fault){r[5]=1;return;}
 if(!applied||applied!=choice||live||clip||file_count())return;
 const volatile uint32_t *buffers=(const volatile uint32_t*)0xc290ec74u;
 if(!PREVIEW_READY&&!buffers[0]&&!buffers[4])return;
 if(!geometry_input()||!dma_available()||!yuv_idle()){r[5]=1;return;}
 if(buffers[0]!=1||buffers[3]!=46||!buffers[4]||!buffers[1]||
    buffers[1]!=*(volatile uint32_t*)0xc1f68bf8u){r[5]=1;return;}
 if(IMP_HANDLE||RING_HANDLE||*(volatile uint32_t*)0xc18c755cu){r[5]=1;return;}
 const volatile uint8_t *m=(const volatile uint8_t*)CTRL;
 if(m[0x6e]||m[0x6f]<2||m[0x6f]>3||m[0x70]>1||m[0x72]==1||
    (m[0x6c]==1&&m[0x71]))return;
 if(m[0x60]!=0||*(const volatile unsigned*)(CTRL+0x64)<1000){
   r[5]=1;return;
 }
 if(RS_CACHE!=0&&RS_CACHE!=4){r[5]=1;return;}
 if(!PREVIEW_READY&&!start_preview()){r[5]=1;return;}
 apply_request(ctx);
 if(!active||!changed||pending||failure||!restore_due){r[5]=1;return;}
 if(!take_buffers()){
    if(session&&!live)end_session();
    r[5]=1;
 }
}
static void admit(uint32_t *r,void *ctx){
 const volatile uint32_t *s=(const volatile uint32_t*)0xc1f4a178u;
 unsigned clean=applied&&choice==applied&&!r[5]&&no_file_task()&&!s[3]&&!s[4];
 admit_request(r,ctx);
 empty_refusal=clean&&r[5]&&no_file_task()&&!s[3]&&!s[4];
}
static void controller(uint32_t *r,void *ctx){
 if(r[4]!=CTRL||changed||*(volatile uint32_t*)0xc18a632cu)return;
 apply_request(ctx);
}
static void record_size(uint32_t *r,void *ctx){
 (void)ctx;
 if(active&&matched&&r[10]==0xc1f697d8u){
  uint16_t *m=(uint16_t*)r[10];
  if(m[0]==3840&&m[1]==2160){m[0]=plans[active].w;m[1]=plans[active].h;}
 }
}
static uint32_t end_session(void){
 unsigned old=seen,m=active;active=driving=0;
 if(m==1){
   if(crop[1]==2688)crop[1]=original[1];
   if(crop[5]==2640)crop[5]=original[5];
   if(crop[7]==2640)crop[7]=original[7];
 }
 if(changed){
  static const uint32_t copies[]={CTRL,ENC_TASK,REC_TASK};
  for(unsigned i=0;i<3;i++){
   volatile uint8_t *b=(volatile uint8_t*)(copies[i]+0x6eu);
   if(!b[0]&&b[1]==(choice==1?3:2))b[1]=saved_code;
  }
  changed=0;
 }
 primed=matched=session=0;
 if(restore_due&&!busy&&!pending)restore_preview();
 if(rs_owned&&!restore_due&&!pending&&!busy)switch_rawrs(0);
 return old;
}
static void select_row(uint32_t *r,void *ctx){
 (void)ctx;if(!active)return;
 primed=0;
 driving=(r[0]==12||r[0]==13);
 if(driving){r[0]+=8;seen|=1;}
}
static void table1(uint32_t *r,void *ctx){
 (void)ctx;
 if(!active||!driving)return;
 if(r[0]==0x115a6c48u){r[0]=(uint32_t)t1;seen|=2;}
 /* Code 4 has its own pair of RAWRS tables. Preserve its 1400x794
  * output allocation while matching the active 3780-row sensor input. */
 else if(r[0]==0x115a67e0u&&installed())r[0]=(uint32_t)t1_preview;
}
static void table2(uint32_t *r,void *ctx){
 (void)ctx;
 if(!active||!driving)return;
 if(r[0]==0x115a7d3cu){r[0]=(uint32_t)t2;seen|=4;}
 else if(r[0]==0x115a7b80u&&installed())r[0]=(uint32_t)t2_preview;
}
static void raw(uint32_t *r,void *ctx){
 (void)ctx;if(!r[1]||!r[2]||(!pending&&(!active||!driving)))return;
 const uint16_t *a=(const uint16_t*)r[1],*b=(const uint16_t*)r[2];
 if(a[0]!=56||a[1]!=186||a[2]!=5600||a[3]!=3174||b[1]!=186)return;
 if(pending)raw_hits++;
 if(!active||!driving)return;
 copybytes(raw_a,a,16);copybytes(raw_b,b,16);
 raw_a[1]=190;raw_a[3]=3780;raw_b[1]=190;
 r[1]=(uint32_t)raw_a;r[2]=(uint32_t)raw_b;seen|=8;
}
static void timing(uint32_t *r,void *ctx){
 (void)ctx;
 if(pending&&r[1]){
   unsigned wide=active&&driving;
   if(tg_hits==0&&r[2]==2&&((const uint32_t*)r[1])[1]==0)tg_hits++;
   else if(tg_hits==1&&r[2]==(wide?3728u:3174u)&&((const uint32_t*)r[1])[1]==(wide?0x00be0038u:0x00ba0038u))tg_hits++;
   else failure|=1;
 }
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
/* Three reference surfaces followed by two 16 KiB hardware tables.
 * Reserve from the unused tail of the old mode-5 pool, after both IMP slots.
 * The stock descriptors and original 4K buffers remain unchanged. */
#define REF_BASE 0xb2800000u
#define REF_DESC 0xc1f68d54u
#define REF_JOB  0xc1d6eaecu
static int codec_ready(void){
 if(!active||!matched||!installed()||!check_bank())return 0;
 const Plan *p=&plans[active];
 return REF_BASE==imp[4]+imp[1] && p->slot<=(old44[4]+old44[1]-REF_BASE-0x8000u)/3u;
}
static void codec_layout(uint32_t *r,void *ctx){
 (void)ctx;
 if(r[4]!=REF_DESC||r[2]!=0xbdd800||r[3]!=0x2398800||r[5]!=0x17bb000||
    !r[0]||(r[0]&255)||!codec_ready())return;
 unsigned slot=plans[active].slot;
 r[0]=REF_BASE;r[2]=slot;r[3]=3*slot;r[5]=2*slot;
}
static int job_ready(void){
 const volatile uint32_t *job=(const volatile uint32_t*)REF_JOB;
 if(!codec_ready())return 0;
 unsigned n=plans[active].slot;
 return job[2]==REF_BASE&&job[3]==n&&job[4]==REF_BASE+n&&job[5]==2*n&&
        job[6]==REF_BASE+3*n&&job[7]==0x8000;
}
static void codec_stride(uint32_t *r,void *ctx){
 (void)ctx;
 if(r[7]==REF_BASE+plans[active].slot&&r[3]==0xbdd800&&job_ready())r[3]=plans[active].slot;
}
static void encoder(uint32_t *r,void *ctx){
 (void)ctx;
 /* The controller can post the encoder job before the first sensor event. */
 unsigned job=r[13]==0x102c9c2du;
 if(active&&(job?job_ready():driving)&&r[2]==3840&&r[3]==2160){
 r[2]=plans[active].w;r[3]=plans[active].h;seen|=128;
 }
}
static void ring(uint32_t *r,void *ctx){
 (void)ctx;if(!installed()||r[0]!=0xc6cc00||r[4]!=44||r[6]!=60)return;
 r[6]=40;
 if(active&&driving&&matched){r[0]=plans[active].slot;seen|=256;}
}
static void ring2(uint32_t *r,void *ctx){
 (void)ctx;if(active&&driving&&r[4]==17&&r[6]<=4&&r[16]==0xc6cc00){r[16]=plans[active].slot;seen|=512;}
}
static void pyramid(uint32_t *r,void *ctx){
 (void)ctx;if(!active||!driving)return;
 if(r[2]>=0x11571d50&&r[2]<0x11571d64){r[1]=plans[active].pyr1;seen|=1024;}
 else if(r[2]>=0x11571dc8&&r[2]<0x11571ddc){r[1]=plans[active].pyr2;seen|=2048;}
}
/* A child with an explicit start is not guaranteed to be checked against
 * the parent's tail. For invalid video requests use the allocator's checked
 * automatic path with a deliberately impossible size. No child is created. */
static void bounds(uint32_t *r,void *ctx){
 (void)ctx;
 if(!installed()||!r[0])return;
 unsigned i=r[1];
 if(i!=44&&i!=27&&i!=17&&i!=29)return;
 const uint32_t *pool=i==17?(const uint32_t*)0x115731acu:(const uint32_t*)shadow[i];
 uint32_t *q=(uint32_t*)r[0];
 if(q[0]!=pool[4])return;
 if(!q[2]||!q[3]||q[3]>pool[1]/q[2]||q[2]*q[3]!=q[1]){
   q[0]=0;q[1]=pool[1]+1;
 }
}
static void started(uint32_t *r,void *ctx){
 (void)ctx;if(!session)return;
 if(!r[0]||!RING_HANDLE){end_session();return;}
 live=1;
}
static void released(uint32_t *r,void *ctx){
 (void)ctx;(void)r;
 if(live&&!RING_HANDLE){live=0;if(!clip)end_session();}
}
/* The native MOVFS task owns all I/O. It increments file_count even on
 * open failure, so a counter change alone cannot signal a valid open. */
#define MOVFS_BASE (*(volatile uint32_t*)0xc1810ee4u)
#define MOVFS_STATE (*(volatile uint32_t*)0xc1810ef0u)
static volatile unsigned failed_open;
static void opened(uint32_t *r,void *ctx){
 (void)ctx;
 if(!session||!virtual_only())return;
 failed_open=0;
 unsigned n=file_count();
 if(!n)return;
 if(!r[0]){
   /* The first MOVFS OPEN returns the index but leaves the pre-cleared
    * status unchanged on an unsuccessful storage call (C1.20 102cabe2).
    * Only report failure on the original, uniquely identified request. */
   uint32_t base=MOVFS_BASE;
   if(n==1&&!clip&&r[4]==base+0x168&&r[5]==base+0x478&&
      *(volatile uint32_t*)(base+4)==1){
     volatile uint32_t *result=(volatile uint32_t*)r[4];
     if(result[0]==1&&!result[1]){
       result[1]=1;
       failed_open=r[4];
     }
   }
   return;
 }
 clip=1;opens++;
}
static void open_reply(uint32_t *r,void *ctx){
 (void)ctx;
 /* The dispatcher set state=1 unconditionally at 102cad02. Revert
  * only our failed first OPEN before MOVSR receives its error. With no
  * fd the native invalid-request branch handles drain and resets MOVFS
  * at 102caf22. Do not close an uninitialised fd or edit file_count. */
 if(!session||!failed_open||!virtual_only())return;
 unsigned result=failed_open;
 failed_open=0;
 if(r[0]==result&&result==MOVFS_BASE+0x168&&file_count()==1&&!clip&&
    MOVFS_STATE==1&&*(volatile uint32_t*)(result+4)==1){
   /* Match the ROM's no-file reply (index 0, error 1). Otherwise
    * 102cace8 latches this error onto slot 1 of the NEXT recording.
    * Retire the unused reservation via the same helper as 102caf32. */
   *(volatile uint32_t*)result=0;
   ((void(*)(unsigned))0x102ca15fu)(1);
   MOVFS_STATE=0;
 }
}
static void close_reply(uint32_t *r,void *ctx){
 (void)ctx;
 /* Capture the close result before 102ca31a repurposes r0. At 102ca334
  * the per-file status replaces the local result even when it is zero.
  * Use the ROM's locked first-error recorder and its close error code. */
 if(!session||!clip||r[0]||!virtual_only()||!file_count())return;
 unsigned base=MOVFS_BASE;
 if(r[5]<base+0x378||r[5]>base+0x3c0||(r[5]&3))return;
 unsigned id=*(volatile uint16_t*)r[5];
 if(!id||id>10||id>*(volatile uint32_t*)(base+8)||
    r[5]!=base+0x370+id*8||r[4]!=base+0x3f0+id*0x88)return;
 ((unsigned(*)(unsigned,unsigned))0x102ca09du)(id,4);
}
static void closed(uint32_t *r,void *ctx){
 (void)ctx;(void)r;
 if(!clip)return;
 closes++;
 if(!file_count()){clip=0;if(!live)end_session();}
}
/* Host-only drive fixture. The physical camera's drive RAM is not here.
 * SDK writer accepts bytes, unlike Z50's late 16-bit transport. Never edit the input.
 * 2/3780 is the YA hypothesis from S128, not a Z30 calibration. */
/* The two movie transitions send cmd4 BEFORE selecting the ISP row.
 * At 0x10117380 the mapper and the stock rate store have both completed.
 * Keep the producer's input and all non-movie modes intact. */
static void initial_rate(uint32_t *r,void *ctx){
 (void)ctx;
 primed=driving=0;
 if(!active||!matched||!installed()||r[5]!=0xc18e4ebcu||
    *(volatile uint32_t*)0xc18e5000u!=VIRTUAL_DRIVE)return;
 volatile uint8_t *s=(volatile uint8_t*)r[5];
 const uint8_t *msg=(const uint8_t*)r[4];
 if(!msg||msg[0]!=5||msg[5]!=2||s[0]!=6||msg[2]!=s[0x5f]||
    (msg[2]!=4&&msg[2]!=5))return;
 const volatile uint8_t *q=(const volatile uint8_t*)(VIRTUAL_DRIVE+0xe24c0u);
 if(*(const volatile uint16_t*)(VIRTUAL_DRIVE+0xe36c0u)!=24||
    q[0]!=0x81||q[1]||q[2]||q[3]!=0x0c||q[4]!=0x21||
    q[13]!=0x34||q[14]!=1||q[15]!=0x66||q[16]!=0x0c)return;
 s[0x5f]=active==1?5:4;
 /* Two native builders pass their temporary 0x58 byte message at sp+0x1c.
  * The mapper saved 10 words including lr. The producers reuse byte 2
  * to populate their timing cache and issue an early period calculation.
  * No writes to direct callers, source descriptors, or retained messages. */
 const uint32_t *sp=r+14;
 if((sp[9]==0x100f10f5u||sp[9]==0x100f177bu)&&msg==(const uint8_t*)(sp+17))
    ((uint8_t*)r[4])[2]=s[0x5f];
 primed=1;
}
/* Carry the selected cadence into the native exposure/timing event. Preserve
 * exposure, policy, all other fields and the sender's message. */
static uint8_t timing_message[0x39] __attribute__((aligned(4)));
static void sensor_rate(uint32_t *r,void *ctx){
 (void)ctx;
 if(!active||!matched||!driving||!installed()||r[0]!=0xc239bbc0u)return;
 if(*(volatile uint32_t*)0xc18e5000u!=VIRTUAL_DRIVE||
    *(volatile uint8_t*)0xc18e4ebcu!=6)return;
 const uint8_t *msg=(const uint8_t*)r[0];
 if((msg[0x24]!=4&&msg[0x24]!=5)||msg[0x38]!=0)return;
 copybytes(timing_message,msg,sizeof(timing_message));
 timing_message[0x24]=active==1?5:4;
 r[0]=(uint32_t)timing_message;
}
static uint8_t virtual_command[24] __attribute__((aligned(4)));
static void observe(uint32_t *r,void *ctx){
 (void)ctx;
 if((!session&&!pending)||r[1]!=24||!r[0])return;
 const uint8_t *q=(const uint8_t*)r[0];
 if(q[0]!=0x81||q[1]||q[2]||q[3]!=0x0c||q[4]!=0x21)return;
 spi_start=q[13]+256u*q[14];spi_lines=q[15]+256u*q[16];
 if(pending&&r[0]==VIRTUAL_DRIVE+0xe24c0u&&spi_start==308&&spi_lines==3174)translated=1;
 if(active&&(driving||(primed&&*(volatile uint8_t*)0xc18e4ebcu==6))&&
    matched&&installed()&&spi_start==308&&spi_lines==3174&&
    *(volatile uint32_t*)0xc18e5000u==VIRTUAL_DRIVE&&r[0]==VIRTUAL_DRIVE+0xe24c0u){
   copybytes(virtual_command,q,24);
   virtual_command[13]=2;virtual_command[14]=0;
   virtual_command[15]=3780&255;virtual_command[16]=3780>>8;
   r[0]=(uint32_t)virtual_command;
   if(pending)translated=2;
 }
}
static void meta(uint32_t *r,void *ctx){
 (void)ctx;if(!active||!driving||r[3]!=3840||r[2]!=2160)return;
 uint16_t *m=(uint16_t*)r[1];
 if(m[80]==3840&&m[81]==2160){
  m[80]=r[3]=plans[active].w;m[81]=r[2]=plans[active].h;seen|=32768;
 }
}
static void alt_size(uint32_t *r,void *ctx){
 (void)ctx;if(active&&driving&&r[0]==0x115a4cbcu)r[0]=(uint32_t)width_height;
}
typedef struct {uint32_t ver,bytes;const Plan *(*plan)(void);const volatile unsigned *flags,*running,*enabled,*clip,*spi_lines,*spi_start,*opens,*closes;} Ops;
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
static const Ops ops={3,sizeof(Ops),plan,&seen,&live,&active,&clip,&spi_lines,&spi_start,&opens,&closes};
#define ADD(name,prio) if(!wl_hook_add(api,&h_##name,name,NULL,prio))return 0
int wl_mod_init(const wl_core_api_t *api){
 if(!check_bank())return 0;
 copybytes(shadow,BANK5,sizeof(shadow));shadow[27]=(uint32_t)imp;shadow[44]=(uint32_t)yuv;
 ADD(select_row,20);
 if(!wl_hook_add(api,&h_row_b,select_row,NULL,WL_HOOK_AFTER|20))return 0;
 if(!wl_hook_add(api,&h_row_c,select_row,NULL,WL_HOOK_AFTER|20))return 0;
 ADD(table1,WL_HOOK_AFTER|20);ADD(table2,WL_HOOK_AFTER|20);
 ADD(raw,20);ADD(timing,20);ADD(frame,20);ADD(size,WL_HOOK_AFTER|20);ADD(encoder,20);
 ADD(ring,20);ADD(ring2,20);ADD(pyramid,20);
 ADD(resize,20);ADD(pyr_frame,20);ADD(resize_slot,WL_HOOK_AFTER|20);
 ADD(codec_layout,20);ADD(codec_stride,20);
 ADD(quiesce,20);ADD(preflight,20);ADD(retire,20);ADD(admit,WL_HOOK_AFTER|20);ADD(controller,20);ADD(record_size,20);ADD(match,20);ADD(meta,20);ADD(imp_size,20);
 ADD(started,WL_HOOK_AFTER|20);ADD(released,WL_HOOK_AFTER|20);
 ADD(alt_size,WL_HOOK_AFTER|20);
 if(!wl_hook_add(api,&h_size2,size,NULL,WL_HOOK_AFTER|20))return 0;
 if(!wl_hook_add(api,&h_size3,size,NULL,WL_HOOK_AFTER|20))return 0;
 if(!wl_hook_add(api,&h_size4,size,NULL,WL_HOOK_AFTER|20))return 0;
 ADD(output_info,WL_HOOK_AFTER|20);
 ADD(open_reply,20);ADD(close_reply,20);
 ADD(opened,WL_HOOK_AFTER|20);ADD(closed,WL_HOOK_AFTER|20);ADD(observe,20);
 ADD(sensor_result,20);ADD(initial_rate,WL_HOOK_AFTER|20);ADD(sensor_rate,20);ADD(bounds,20);ADD(layout,20);
 return wl_service_add(api,"n510z.og",&ops)&&wl_register_menu(api,&page);
}
