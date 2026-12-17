/* PC lab. Single pending diagnostic record. Never perform file I/O from the UI.
 * Calling convention based on the pinned SDK's core_rt.c, lines 486-521.
 * Only the virtual C1.20 fixture is supported. */
static Sample queued;
static volatile unsigned ready;
static volatile int last_write;
static const char log_path[]="A:\\Z30\\Z30TEST.BIN";
static int defer_sample(const Sample *s) {
    if (__atomic_load_n(&ready,__ATOMIC_ACQUIRE))return 0;
    queued=*s;
    __atomic_store_n(&ready,1,__ATOMIC_RELEASE);
    return 1;
}
static const Sink deferred={1,sizeof(Sink),defer_sample};
#define FS_OK 0x04370080u
#ifndef HOST_CARD
/* Only the modeled drive may opt into the file adapter. */
static int virtual_board(void){return *(volatile uint32_t*)0xc18e5000u==0x55000000u;}
#define card_path ((uint32_t (*)(void *,const char *))0x1033829fu)
#define card_open ((uint32_t (*)(void *,uint32_t,uint32_t))0x103382a3u)
#define card_fd_close ((uint32_t (*)(uint32_t))0x102c89efu)
#define card_clean ((void (*)(void *,uint32_t))0x10204b0du)
#define card_write ((uint32_t (*)(uint32_t,const void *,uint32_t,uint32_t *))0x102c8a6bu)
#define card_close ((uint32_t (*)(void *))0x1033832fu)
#endif
static void flush_sample(void *ctx) {
    (void)ctx;
    if(!__atomic_load_n(&ready,__ATOMIC_ACQUIRE)||!og||*og->running||*og->clip||!virtual_board())return;
    uint32_t obj[12]={0},written=0;
    obj[2]=0xffffffffu;
    card_path(obj,log_path);
    if(card_open(obj,0x301,0)!=FS_OK) {
        if((int32_t)obj[2]>=0)card_fd_close(obj[2]);
        last_write=-1;
    } else {
        card_clean(&queued,sizeof queued);
        uint32_t rc=card_write(obj[2],&queued,sizeof queued,&written);
        uint32_t closed=card_close(obj);
        last_write=(rc||written!=sizeof queued)?-2:closed!=FS_OK?-3:1;
    }
    __atomic_store_n(&ready,0,__ATOMIC_RELEASE);
}
