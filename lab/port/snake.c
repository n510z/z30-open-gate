#include "wl_sdk.h"
/*
 * Reconstruction project — Nikon Z50 C2.60.
 * apps/snake.h — игра «Змейка»: переносимое ядро + отрисовка в GUI-оверлей.
 *
 * Ядро (snake_core.c) не знает о камере: на вход — маска логических клавиш
 * KEY_* (fw/exmcu.h) раз в тик, на выход — состояние поля. Отрисовка пишет в
 * буфер формата 0x107 (YUV422 пары [Y0,Y1,U,V] + альфа 1 Б/пиксель) — это
 * формат GUI-оверлея контроллера дисплея (hw/hw_map_ext.h) [М].
 * Проверка: tools/test_snake_host.py (хост-gcc, сценарии + PPM-кадр).
 */
#ifndef RECON_APPS_SNAKE_H
#define RECON_APPS_SNAKE_H

#include <stdint.h>

#define SNAKE_W        36            /* клеток по горизонтали (720/20) */
#define SNAKE_H        24            /* клеток по вертикали (480/20) */
#define SNAKE_CELL     20            /* пикселей на клетку при 720x480 */
#define SNAKE_MAX      (SNAKE_W * SNAKE_H)

typedef enum { DIR_UP, DIR_RIGHT, DIR_DOWN, DIR_LEFT } snake_dir_t;
typedef enum { SNAKE_RUN, SNAKE_PAUSE, SNAKE_OVER, SNAKE_QUIT } snake_state_t;

typedef struct { uint8_t x, y; } snake_pt_t;

typedef struct {
    snake_pt_t  body[SNAKE_MAX];     /* кольцевой буфер, head = body[head] */
    uint16_t    head, len;
    snake_dir_t dir, next_dir;
    snake_pt_t  food;
    snake_state_t state;
    uint32_t    rng;                 /* xorshift32 */
    uint32_t    score;
    uint16_t    step_ticks;          /* тиков на шаг (скорость) */
    uint16_t    tick;
    uint16_t    prev_keys;
    uint8_t     occ[SNAKE_MAX];      /* занятость клеток телом */
} snake_t;

void     snake_init(snake_t *g, uint32_t seed);
/* Один тик (~33 мс). keys — текущая маска KEY_*; фронты считаются внутри.
 * Возврат: 1, если поле изменилось (нужно перерисовать). */
int      snake_tick(snake_t *g, uint16_t keys);
int      snake_cell(const snake_t *g, int x, int y); /* 0 пусто, 1 тело, 2 голова, 3 еда */

/* Поверхность формата 0x107 */
typedef struct {
    uint8_t *color;                  /* W*H*2 байт: пары [Y0,Y1,U,V] */
    uint8_t *alpha;                  /* W*H байт */
    uint16_t w, h;                   /* пиксели (w чётное) */
    uint16_t color_stride, alpha_stride;
} osd_surface_t;

void     osd_fill_rect(const osd_surface_t *s, int x, int y, int w, int h,
                       uint8_t r, uint8_t g, uint8_t b, uint8_t a);
void     snake_render(const snake_t *g, const osd_surface_t *s);

#endif /* RECON_APPS_SNAKE_H */

enum { KEY_UP=1,KEY_DOWN=2,KEY_LEFT=4,KEY_RIGHT=8,KEY_OK=16,KEY_MENU=32 };
static uint32_t rng_next(snake_t *g)
{
    uint32_t x = g->rng;              /* xorshift32: детерминирован для тестов */
    x ^= x << 13; x ^= x >> 17; x ^= x << 5;
    return g->rng = x ? x : 0x2545f491u;
}

static int idx(int x, int y) { return y * SNAKE_W + x; }

static void place_food(snake_t *g)
{
    uint32_t free_cells = SNAKE_MAX - g->len;
    if (!free_cells) { g->state = SNAKE_OVER; return; }
    uint32_t k = rng_next(g) % free_cells;   /* k-я свободная клетка: еда не попадёт в тело */
    for (int i = 0; i < SNAKE_MAX; i++) {
        if (!g->occ[i] && k-- == 0) {
            g->food.x = (uint8_t)(i % SNAKE_W);
            g->food.y = (uint8_t)(i / SNAKE_W);
            return;
        }
    }
}

void snake_init(snake_t *g, uint32_t seed)
{
    uint8_t *p = (uint8_t *)g;
    for (uint32_t i = 0; i < sizeof(*g); i++) { p[i] = 0; }
    g->rng = seed ? seed : 1u;
    g->len = 3;
    g->head = 2;
    for (int i = 0; i < 3; i++) {    /* по центру, голова справа */
        g->body[i].x = (uint8_t)(SNAKE_W / 2 - 2 + i);
        g->body[i].y = SNAKE_H / 2;
        g->occ[idx(g->body[i].x, g->body[i].y)] = 1;
    }
    g->dir = g->next_dir = DIR_RIGHT;
    g->step_ticks = 6;               /* ~5 шагов/с при тике 33 мс */
    g->state = SNAKE_RUN;
    place_food(g);
}

static void handle_keys(snake_t *g, uint16_t keys)
{
    uint16_t pressed = keys & (uint16_t)~g->prev_keys;   /* только фронты */
    g->prev_keys = keys;
    if (pressed & KEY_MENU) { g->state = SNAKE_QUIT; return; }
    if (pressed & KEY_OK) {
        if (g->state == SNAKE_OVER) { snake_init(g, rng_next(g)); return; }
        g->state = g->state == SNAKE_RUN ? SNAKE_PAUSE : SNAKE_RUN;
    }
    /* разворот на 180° запрещён: сравниваем с ТЕКУЩИМ направлением шага */
    if ((pressed & KEY_UP) && g->dir != DIR_DOWN) { g->next_dir = DIR_UP; }
    else if ((pressed & KEY_DOWN) && g->dir != DIR_UP) { g->next_dir = DIR_DOWN; }
    else if ((pressed & KEY_LEFT) && g->dir != DIR_RIGHT) { g->next_dir = DIR_LEFT; }
    else if ((pressed & KEY_RIGHT) && g->dir != DIR_LEFT) { g->next_dir = DIR_RIGHT; }
}

static int step(snake_t *g)
{
    static const int8_t dx[4] = { 0, 1, 0, -1 }, dy[4] = { -1, 0, 1, 0 };
    g->dir = g->next_dir;
    snake_pt_t h = g->body[g->head];
    int nx = h.x + dx[g->dir], ny = h.y + dy[g->dir];
    if (nx < 0 || ny < 0 || nx >= SNAKE_W || ny >= SNAKE_H) { g->state = SNAKE_OVER; return 1; }
    int eat = nx == g->food.x && ny == g->food.y;
    uint16_t tail = (uint16_t)((g->head + SNAKE_MAX + 1 - g->len) % SNAKE_MAX);
    if (!eat) {                      /* хвост уходит раньше, чем голова занимает клетку */
        g->occ[idx(g->body[tail].x, g->body[tail].y)] = 0;
    }
    if (g->occ[idx(nx, ny)]) { g->state = SNAKE_OVER; return 1; }
    g->head = (uint16_t)((g->head + 1) % SNAKE_MAX);
    g->body[g->head].x = (uint8_t)nx;
    g->body[g->head].y = (uint8_t)ny;
    g->occ[idx(nx, ny)] = 1;
    if (eat) {
        g->len++;
        g->score += 10;
        if (g->step_ticks > 2 && g->len % 5 == 0) { g->step_ticks--; }   /* ускорение */
        place_food(g);
    }
    return 1;
}

int snake_tick(snake_t *g, uint16_t keys)
{
    snake_state_t before = g->state;
    handle_keys(g, keys);
    if (g->state != SNAKE_RUN) { return g->state != before; }
    if (++g->tick < g->step_ticks) { return 0; }
    g->tick = 0;
    return step(g);
}

int snake_cell(const snake_t *g, int x, int y)
{
    if (x == g->food.x && y == g->food.y) { return 3; }
    snake_pt_t h = g->body[g->head];
    if (x == h.x && y == h.y) { return 2; }
    return g->occ[idx(x, y)] ? 1 : 0;
}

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
